"""
ECAP Forma API
Handles Excel upload, AI column mapping, ECAP generation, and email distribution.
"""
import os
import uuid
import logging
from datetime import datetime

import redis
from flask import Blueprint, request, jsonify, g, current_app, send_file
from werkzeug.utils import secure_filename

from marshmallow import ValidationError

from ..models import db, FormaJob, ECAP_COLUMNS, Audit, User
from ..middleware.auth import require_auth, log_api_access
from ..schemas import FormaEmailSchema
from ._helpers import safe_int
from ..constants import UserRole
from .access import can_access_audit

DOWNLOAD_TICKET_TTL = 60  # seconds — short-lived ticket for send_file redirect


def _redis_client():
    url = current_app.config.get('CACHE_REDIS_URL', 'redis://localhost:6379/2')
    return redis.from_url(url, decode_responses=True)

logger = logging.getLogger(__name__)

forma_bp = Blueprint('forma', __name__)

ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}


def _allowed_file(filename: str) -> bool:
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def _role_value(user) -> str:
    role = getattr(user, 'role', '')
    return role.value if hasattr(role, 'value') else str(role)


def _can_manage_forma_job(user, job: FormaJob) -> bool:
    return job.created_by == user.id or _role_value(user) in {
        UserRole.AUDIT_HEAD.value,
        UserRole.SUPER_ADMIN.value,
    }


def _upload_dir() -> str:
    path = current_app.config.get('FORMA_UPLOAD_DIR', '/tmp/aura_forma')  # nosec B108
    os.makedirs(path, exist_ok=True)
    return path


def _resolve_path(relative_filename: str) -> str:
    """Resolve a stored relative filename to a full absolute path.

    FormaJob.source_path and FormaJob.output_path store only the filename
    (e.g. ``abc123.xlsx``), not the full filesystem path.  This means the
    records remain valid even if FORMA_UPLOAD_DIR is reconfigured.
    Always call this before any OS-level file operation.
    """
    return os.path.join(_upload_dir(), relative_filename)


# ── Upload + column detection ────────────────────────────────────────────────

@forma_bp.route('/upload', methods=['POST'])
@require_auth
def upload_source():
    """
    Upload a source Excel/CSV file. Extracts column headers and row count.

    Multipart form fields:
        file     — the Excel/CSV file (required)
        auditId  — UUID of the related audit (optional)

    Response:
        { jobId, sourceFilename, sourceColumns: [...], sourceRowCount, ecapColumns: [...] }
    """
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if not file.filename or not _allowed_file(file.filename):
        return jsonify({'error': 'File must be .xlsx, .xls, or .csv'}), 400

    audit_id = request.form.get('auditId')
    if audit_id:
        audit = db.session.get(Audit, audit_id)
        if not audit or audit.deleted_at is not None:
            return jsonify({'error': 'Audit not found'}), 404
        if not can_access_audit(g.current_user, audit):
            return jsonify({'error': 'You do not have access to this audit'}), 403

    # Save file
    safe_name = secure_filename(file.filename)
    job_id = str(uuid.uuid4())
    ext = safe_name.rsplit('.', 1)[1].lower()
    stored_name = f'{job_id}.{ext}'
    stored_path = os.path.join(_upload_dir(), stored_name)
    file.save(stored_path)

    # Extract headers + row count
    try:
        columns, row_count = _extract_columns(stored_path, ext)
    except Exception as exc:
        os.remove(stored_path)
        logger.error('Column extraction failed for %s: %s', safe_name, exc)
        return jsonify({'error': f'Could not read file: {exc}'}), 422

    if not columns:
        os.remove(stored_path)
        return jsonify({'error': 'File has no header row or is empty'}), 422

    job = FormaJob(
        id=job_id,
        audit_id=audit_id,
        created_by=g.current_user.id,
        source_filename=safe_name,
        source_path=stored_name,   # relative filename only — resolve via _resolve_path()
        source_columns=columns,
        source_row_count=row_count,
        status='uploaded',
    )
    db.session.add(job)
    db.session.commit()

    log_api_access(
        resource_type='forma', action='upload',
        resource_id=job_id, success=True,
        details={'filename': safe_name, 'columns': len(columns), 'rows': row_count},
    )

    return jsonify({
        'jobId': job_id,
        'sourceFilename': safe_name,
        'sourceColumns': columns,
        'sourceRowCount': row_count,
        'ecapColumns': ECAP_COLUMNS,
    }), 201


def _extract_columns(path: str, ext: str):
    """Return (list_of_headers, data_row_count)."""
    if ext == 'csv':
        import csv
        with open(path, newline='', encoding='utf-8-sig') as f:
            reader = csv.reader(f)
            headers = [str(h).strip() for h in next(reader, [])]
            row_count = sum(1 for _ in reader)
        return headers, row_count

    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(min_row=1, max_row=2, values_only=True))
    wb.close()

    if not rows:
        return [], 0

    headers = [str(v).strip() for v in rows[0] if v is not None]

    # Count data rows (re-open for full count on large files)
    wb2 = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws2 = wb2.active
    row_count = max(0, ws2.max_row - 1) if ws2.max_row else 0
    wb2.close()

    return headers, row_count


# ── AI mapping ───────────────────────────────────────────────────────────────

@forma_bp.route('/map/<string:job_id>', methods=['POST'])
@require_auth
def trigger_ai_map(job_id):
    """
    Queue the AI column mapping task for a job.

    The task runs asynchronously. Poll GET /forma/job/<job_id> for status.
    Allowed from: 'uploaded' status only.

    Response:
        { jobId, taskId, status: 'ai_mapping' }
    """
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if job.created_by != g.current_user.id:
        return jsonify({'error': 'Forbidden'}), 403
    if job.status not in ('uploaded', 'failed'):
        return jsonify({'error': f'Cannot start AI mapping from status "{job.status}"'}), 409

    from ..tasks.forma_tasks import forma_ai_map
    task = forma_ai_map.delay(job_id)

    log_api_access(resource_type='forma', action='trigger_ai_map', resource_id=job_id, success=True)

    return jsonify({'jobId': job_id, 'taskId': task.id, 'status': 'ai_mapping'}), 202


# ── Approve mapping ──────────────────────────────────────────────────────────

@forma_bp.route('/approve/<string:job_id>', methods=['POST'])
@require_auth
def approve_mapping(job_id):
    """
    Submit the human-approved column mapping and queue ECAP generation.

    Request body:
        {
            "mapping": { "Source Col A": "Exception Description", "Source Col B": null, ... }
        }

    Values must be ECAP column names or null (skip).

    Response:
        { jobId, taskId, status: 'generating' }
    """
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if job.created_by != g.current_user.id:
        return jsonify({'error': 'Forbidden'}), 403
    if job.status not in ('awaiting_review', 'uploaded', 'failed'):
        return jsonify({'error': f'Cannot approve from status "{job.status}"'}), 409

    data = request.get_json() or {}
    mapping = data.get('mapping')
    if not isinstance(mapping, dict):
        return jsonify({'error': '"mapping" must be an object'}), 400

    # Validate values
    valid_ecap = set(ECAP_COLUMNS)
    clean = {}
    for src, tgt in mapping.items():
        if tgt is not None and tgt not in valid_ecap:
            return jsonify({'error': f'"{tgt}" is not a valid ECAP column'}), 400
        clean[str(src)] = tgt

    job.approved_mapping = clean
    job.status = 'approved'
    db.session.commit()

    from ..tasks.forma_tasks import forma_generate
    task = forma_generate.delay(job_id)

    log_api_access(resource_type='forma', action='approve_mapping', resource_id=job_id, success=True)

    return jsonify({'jobId': job_id, 'taskId': task.id, 'status': 'generating'}), 202


# ── Job status + list ────────────────────────────────────────────────────────

@forma_bp.route('/job/<string:job_id>', methods=['GET'])
@require_auth
def get_job(job_id):
    """Get current state of a FormaJob."""
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if not _can_manage_forma_job(g.current_user, job):
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify(job.to_dict()), 200


@forma_bp.route('/jobs', methods=['GET'])
@require_auth
def list_jobs():
    """
    List FormaJobs for the current user (or all if audit_head/super_admin).

    Query params:
        auditId — filter by audit
        status  — filter by status
        page    — page number (default 1)
        limit   — items per page (default 20, max 100)
    """
    user = g.current_user
    audit_id = request.args.get('auditId')
    status_f = request.args.get('status')
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=20, min_val=1, max_val=100)

    q = FormaJob.query
    if _role_value(user) not in (UserRole.AUDIT_HEAD.value, UserRole.SUPER_ADMIN.value):
        q = q.filter_by(created_by=user.id)
    elif _role_value(user) == UserRole.AUDIT_HEAD.value:
        q = q.outerjoin(Audit, FormaJob.audit_id == Audit.id).filter(
            (FormaJob.audit_id.is_(None)) | (Audit.department == user.department)
        )
    if audit_id:
        audit = db.session.get(Audit, audit_id)
        if not audit or audit.deleted_at is not None:
            return jsonify({'error': 'Audit not found'}), 404
        if not can_access_audit(user, audit):
            return jsonify({'error': 'You do not have access to this audit'}), 403
        q = q.filter(FormaJob.audit_id == audit_id)
    if status_f:
        q = q.filter_by(status=status_f)

    total = q.count()
    jobs = q.order_by(FormaJob.created_at.desc()).offset((page - 1) * limit).limit(limit).all()
    return jsonify({
        'jobs': [j.to_dict() for j in jobs],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


# ── Download output ──────────────────────────────────────────────────────────

@forma_bp.route('/ticket/<string:job_id>', methods=['POST'])
@require_auth
def issue_download_ticket(job_id):
    """
    Issue a short-lived (60 s) one-time download ticket for a Forma output file.

    The returned ticket UUID is passed as ?ticket=<uuid> when the browser
    navigates to /forma/download/<job_id>. This prevents CSRF abuse of the
    download endpoint — browsers can follow a plain <a href> without CORS
    headers, so we gate the unauthenticated-cookie path behind a ticket.

    Response: { "ticket": "<uuid>" }
    """
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if not _can_manage_forma_job(g.current_user, job):
        return jsonify({'error': 'Forbidden'}), 403
    if job.status != 'ready':
        return jsonify({'error': 'File not ready yet'}), 409

    ticket = str(uuid.uuid4())
    try:
        r = _redis_client()
        r.setex(f'forma_ticket:{ticket}', DOWNLOAD_TICKET_TTL, job_id)
    except Exception as exc:
        logger.error('Redis ticket store failed for job %s: %s', job_id, exc)
        return jsonify({'error': 'Could not issue download ticket'}), 503

    return jsonify({'ticket': ticket}), 200


@forma_bp.route('/download/<string:job_id>', methods=['GET'])
def download_output(job_id):
    """
    Download the generated ECAP Excel file.

    Accepts either:
      - A valid ?ticket=<uuid> query parameter (browser navigation, 60 s TTL), or
      - A valid session cookie / Authorization header (API / programmatic access).

    The ticket path requires no auth header — it is validated against Redis.
    """
    ticket = request.args.get('ticket')

    if ticket:
        # Ticket-based path: no session cookie needed
        try:
            r = _redis_client()
            stored_job_id = r.getdel(f'forma_ticket:{ticket}')
        except Exception as exc:
            logger.error('Redis ticket lookup failed: %s', exc)
            return jsonify({'error': 'Ticket service unavailable'}), 503

        if not stored_job_id or stored_job_id != job_id:
            return jsonify({'error': 'Invalid or expired download ticket'}), 403
    else:
        # Cookie / Authorization header path — require authenticated session
        from ..middleware.auth import get_token_from_request, decode_token
        from ..models import RevokedToken
        import jwt as _jwt

        token = get_token_from_request()
        if not token:
            return jsonify({'error': 'Missing authentication token'}), 401
        try:
            payload = decode_token(token)
            jti = payload.get('jti')
            if jti and RevokedToken.is_revoked(jti):
                return jsonify({'error': 'Token has been revoked'}), 401
            current_user = db.session.get(User, payload['sub'])
        except _jwt.InvalidTokenError:
            return jsonify({'error': 'Invalid token'}), 401

        if not current_user or not current_user.is_active:
            return jsonify({'error': 'Unauthorized'}), 401

        job = db.session.get(FormaJob, job_id)
        if not job:
            return jsonify({'error': 'Job not found'}), 404
        if not _can_manage_forma_job(current_user, job):
            return jsonify({'error': 'Forbidden'}), 403

    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if job.status != 'ready' or not job.output_path:
        return jsonify({'error': 'File not ready yet'}), 409
    abs_output = _resolve_path(job.output_path)
    if not os.path.exists(abs_output):
        return jsonify({'error': 'Output file not found on disk'}), 404

    log_api_access(resource_type='forma', action='download', resource_id=job_id, success=True)

    return send_file(
        abs_output,
        as_attachment=True,
        download_name=job.output_filename or f'ECAP_{job_id}.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    )


# ── Email distribution ───────────────────────────────────────────────────────

@forma_bp.route('/email/send/<string:job_id>', methods=['POST'])
@require_auth
def send_email(job_id):
    """
    Send the generated ECAP Excel to the specified recipients.

    Request body:
        {
            "recipients": ["user@ecobank.com", ...],
            "subject":    "ECAP Exceptions — Q1 2026 IT Audit"   (optional)
        }

    Response:
        { sent: true, recipients: [...], jobId }
    """
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if not _can_manage_forma_job(g.current_user, job):
        return jsonify({'error': 'Forbidden'}), 403
    if job.status != 'ready' or not job.output_path:
        return jsonify({'error': 'ECAP file is not ready'}), 409
    abs_output = _resolve_path(job.output_path)
    if not os.path.exists(abs_output):
        return jsonify({'error': 'Output file not found on disk'}), 404

    try:
        data = FormaEmailSchema().load(request.get_json() or {})
    except ValidationError as exc:
        return jsonify({'error': 'Invalid request', 'details': exc.messages}), 400

    recipients = data['recipients']
    subject = data.get('subject') or f'ECAP Exceptions — {job.source_filename}'

    try:
        from ..services.email_service import mail
        from flask_mail import Message

        msg = Message(
            subject=subject,
            recipients=recipients,
            body=(
                f'Please find attached the ECAP exception report generated from '
                f'{job.source_filename}.\n\n'
                f'Generated: {datetime.utcnow().strftime("%d %b %Y %H:%M")} UTC\n'
                f'Generated by: AURA Forma\n\n'
                f'This is an automated message from the AURA Audit Intelligence Platform.'
            ),
        )
        with open(abs_output, 'rb') as f:
            msg.attach(
                job.output_filename or 'ECAP.xlsx',
                'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                f.read(),
            )
        mail.send(msg)

    except Exception as exc:
        logger.error('FormaJob %s email failed: %s', job_id, exc)
        return jsonify({'error': f'Email failed: {exc}'}), 500

    job.email_recipients = recipients
    job.email_subject = subject
    job.email_sent_at = datetime.utcnow()
    job.status = 'emailed'
    db.session.commit()

    log_api_access(
        resource_type='forma', action='email_send', resource_id=job_id, success=True,
        details={'recipients': recipients, 'subject': subject},
    )

    return jsonify({'sent': True, 'recipients': recipients, 'jobId': job_id}), 200


@forma_bp.route('/email/status/<string:job_id>', methods=['GET'])
@require_auth
def email_status(job_id):
    """Check whether the ECAP email has been sent for a job."""
    job = db.session.get(FormaJob, job_id)
    if not job:
        return jsonify({'error': 'Job not found'}), 404
    if not _can_manage_forma_job(g.current_user, job):
        return jsonify({'error': 'Forbidden'}), 403
    return jsonify({
        'jobId': job_id,
        'sent': job.email_sent_at is not None,
        'sentAt': job.email_sent_at.isoformat() if job.email_sent_at else None,
        'recipients': job.email_recipients or [],
        'subject': job.email_subject,
    }), 200


# ── ECAP column reference ────────────────────────────────────────────────────

@forma_bp.route('/ecap-columns', methods=['GET'])
@require_auth
def ecap_columns():
    """Return the list of standard ECAP template columns."""
    return jsonify({'columns': ECAP_COLUMNS}), 200
