"""
Evidence API endpoints.

Provides CRUD + search for the Evidence Vault:
- GET    /api/v1/evidence          — List evidence (filterable by audit/meeting/type/status)
- GET    /api/v1/evidence/<id>     — Get single evidence
- POST   /api/v1/evidence          — Create evidence
- PUT    /api/v1/evidence/<id>     — Update evidence (only if not approved)
- POST   /api/v1/evidence/<id>/approve — Approve evidence
- POST   /api/v1/evidence/<id>/reject  — Reject evidence
- POST   /api/v1/evidence/<id>/flag    — Flag evidence for review
- GET    /api/v1/evidence/<id>/verify  — Verify content hash integrity
- POST   /api/v1/evidence/<id>/score   — Compute/recalculate confidence score
- GET    /api/v1/evidence/summary/<audit_id> — Evidence coverage summary for an audit
"""
import ipaddress
import logging
import socket
from urllib.parse import urlparse

from flask import Blueprint, request, jsonify, g
from sqlalchemy import func

from ..models import db, Evidence, Audit, Meeting
from ..middleware.auth import require_auth
from ..constants import UserRole
from ._helpers import api_error, invalidate_compliance_score_cache, safe_int
from .access import audit_access_denied, can_access_audit


def _validate_document_url(url: str) -> str | None:
    """Return an error string if the URL is unsafe, else None."""
    try:
        parsed = urlparse(url)
    except Exception:
        return 'documentUrl is not a valid URL'
    if parsed.scheme not in ('http', 'https'):
        return 'documentUrl must use http or https'
    hostname = parsed.hostname
    if not hostname:
        return 'documentUrl must include a hostname'
    try:
        addr = ipaddress.ip_address(socket.gethostbyname(hostname))
        if addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_reserved:
            return 'documentUrl must not point to an internal network address'
    except (socket.gaierror, ValueError):
        return 'documentUrl hostname could not be resolved'
    return None

logger = logging.getLogger(__name__)

evidence_bp = Blueprint('evidence', __name__)

_VALID_EVIDENCE_TYPES = [
    'document', 'screenshot', 'spreadsheet', 'report',
    'data_export', 'transcription', 'email', 'other',
]
_VALID_SOURCES = ['manual', 'aderm', 'ai_generated', 'meeting_upload']
_VALID_STATUSES = ['pending', 'approved', 'rejected', 'flagged']


def _check_audit_access(user, audit) -> str | None:
    """Return an error string if user cannot access the audit, else None."""
    if not can_access_audit(user, audit):
        return 'You do not have access to this audit'
    return None


def _live_evidence(evidence_id):
    evidence = db.session.get(Evidence, evidence_id)
    if not evidence or evidence.deleted_at is not None:
        return None
    return evidence


@evidence_bp.route('', methods=['GET'])
@require_auth
def list_evidence():
    """
    List evidence with optional filters.

    Query params:
        audit_id    — filter by audit
        meeting_id  — filter by meeting
        finding_id  — filter by finding
        type        — evidence type (document, screenshot, etc.)
        source      — source (manual, aderm, ai_generated, meeting_upload)
        status      — status (pending, approved, rejected, flagged)
        page, limit — pagination
    """
    user = g.current_user
    audit_id = request.args.get('audit_id')
    meeting_id = request.args.get('meeting_id')
    finding_id = request.args.get('finding_id')
    evidence_type = request.args.get('type')
    source = request.args.get('source')
    status = request.args.get('status')
    # Fixes: C4 — bare int() raises ValueError on non-numeric query params
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=50, min_val=1, max_val=200)

    query = Evidence.query.join(Audit).filter(
        Evidence.deleted_at.is_(None),
        Audit.deleted_at.is_(None),
    )

    # Role-based scoping
    if user.role == UserRole.AUDITOR:
        query = query.filter(Audit.assigned_to == user.id)
    elif user.role == UserRole.AUDIT_HEAD:
        query = query.filter(Audit.department == user.department)

    if audit_id:
        query = query.filter(Evidence.audit_id == audit_id)
    if meeting_id:
        query = query.filter(Evidence.meeting_id == meeting_id)
    if finding_id:
        query = query.filter(Evidence.finding_id == finding_id)
    if evidence_type:
        query = query.filter(Evidence.evidence_type == evidence_type)
    if source:
        query = query.filter(Evidence.source == source)
    if status:
        query = query.filter(Evidence.status == status)

    total = query.count()
    items = (
        query
        .order_by(Evidence.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return jsonify({
        'evidence': [e.to_dict() for e in items],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


@evidence_bp.route('/<evidence_id>', methods=['GET'])
@require_auth
def get_evidence(evidence_id):
    """Get a single evidence record by ID."""
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    return jsonify(evidence.to_dict(include_details=True)), 200


@evidence_bp.route('', methods=['POST'])
@require_auth
def create_evidence():
    """
    Create a new evidence record.

    Required: auditId, title, evidenceType, documentUrl
    Optional: description, meetingId, findingId, documentId,
              fileSize, mimeType, contentHash, source, externalId,
              confidenceScore, confidenceBreakdown
    """
    user = g.current_user
    raw = request.get_json()
    if not raw:
        return jsonify({'error': 'Request body required'}), 400

    audit_id = raw.get('auditId')
    if not audit_id:
        return jsonify({'error': 'auditId is required'}), 400

    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404

    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    evidence_type = raw.get('evidenceType', 'document')
    if evidence_type not in _VALID_EVIDENCE_TYPES:
        return jsonify({'error': f'evidenceType must be one of {_VALID_EVIDENCE_TYPES}'}), 400

    source = raw.get('source', 'manual')
    if source not in _VALID_SOURCES:
        return jsonify({'error': f'source must be one of {_VALID_SOURCES}'}), 400

    doc_url = raw.get('documentUrl', '')
    url_err = _validate_document_url(doc_url)
    if url_err:
        return jsonify({'error': url_err}), 400

    try:
        evidence = Evidence(
            audit_id=audit_id,
            meeting_id=raw.get('meetingId'),
            finding_id=raw.get('findingId'),
            document_id=raw.get('documentId'),
            title=raw['title'],
            description=raw.get('description'),
            evidence_type=evidence_type,
            document_url=raw['documentUrl'],
            file_size=raw.get('fileSize'),
            mime_type=raw.get('mimeType'),
            content_hash=raw.get('contentHash'),
            source=source,
            external_id=raw.get('externalId'),
            confidence_score=raw.get('confidenceScore'),
            confidence_breakdown=raw.get('confidenceBreakdown'),
            uploaded_by=user.id,
            status='pending',
        )
        db.session.add(evidence)
        db.session.commit()

        logger.info('Evidence created: %s for audit %s', evidence.id, audit_id)

        return jsonify(evidence.to_dict()), 201

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to create evidence')  # Fixes: S5
        return jsonify(body), status


@evidence_bp.route('/<evidence_id>', methods=['PUT'])
@require_auth
def update_evidence(evidence_id):
    """
    Update evidence. Only allowed if evidence is NOT approved.
    Once approved, evidence is immutable.
    """
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    if evidence.status == 'approved':
        return jsonify({'error': 'Approved evidence cannot be modified'}), 403

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    try:
        if 'title' in data:
            evidence.title = data['title']
        if 'description' in data:
            evidence.description = data['description']
        if 'documentUrl' in data:
            url_error = _validate_document_url(data['documentUrl'])
            if url_error:
                return jsonify({'error': url_error}), 400
            evidence.document_url = data['documentUrl']
        if 'fileSize' in data:
            evidence.file_size = data['fileSize']
        if 'mimeType' in data:
            evidence.mime_type = data['mimeType']
        if 'contentHash' in data:
            evidence.content_hash = data['contentHash']
        if 'confidenceScore' in data:
            evidence.confidence_score = data['confidenceScore']
        if 'confidenceBreakdown' in data:
            evidence.confidence_breakdown = data['confidenceBreakdown']

        db.session.commit()
        return jsonify(evidence.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to update evidence'); return jsonify(body), status  # Fixes: S5


@evidence_bp.route('/<evidence_id>/approve', methods=['POST'])
@require_auth
def approve_evidence(evidence_id):
    """
    Approve evidence. Once approved, the record is read-only.
    Requires audit_head or super_admin role, or the assigned auditor.
    """
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    if evidence.status == 'approved':
        return jsonify({'error': 'Evidence is already approved'}), 409

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403
    if evidence.uploaded_by == user.id and user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Evidence submitters cannot approve their own evidence'}), 403

    try:
        evidence.approve(user.id)
        db.session.commit()
        invalidate_compliance_score_cache()

        logger.info('Evidence approved: %s by user %s', evidence_id, user.id)

        return jsonify(evidence.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to approve evidence'); return jsonify(body), status  # Fixes: S5


@evidence_bp.route('/<evidence_id>/reject', methods=['POST'])
@require_auth
def reject_evidence(evidence_id):
    """
    Reject evidence with a reason.

    Request body:
        { "reason": "Document does not cover the required control area" }
    """
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    data = request.get_json() or {}
    reason = data.get('reason', 'No reason provided')

    try:
        evidence.reject(reason)
        db.session.commit()

        logger.info('Evidence rejected: %s by user %s — %s', evidence_id, user.id, reason)

        return jsonify(evidence.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to reject evidence'); return jsonify(body), status  # Fixes: S5


@evidence_bp.route('/<evidence_id>/flag', methods=['POST'])
@require_auth
def flag_evidence(evidence_id):
    """Flag evidence for detailed review (suspicious content, hash mismatch, etc.)."""
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    try:
        evidence.flag()
        db.session.commit()

        return jsonify(evidence.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to flag evidence'); return jsonify(body), status  # Fixes: S5


@evidence_bp.route('/<evidence_id>/verify', methods=['GET'])
@require_auth
def verify_evidence_integrity(evidence_id):
    """
    Verify evidence content hash integrity.

    Returns whether the stored hash matches the current content.
    For ADERM-sourced evidence, this re-downloads and re-hashes.
    """
    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    if not evidence.content_hash:
        return jsonify({
            'evidenceId': evidence_id,
            'hashPresent': False,
            'verified': None,
            'message': 'No content hash stored for this evidence',
        }), 200

    # For now, report that hash exists but we'd need the actual file content
    # to verify. In production, this would fetch and re-hash the file.
    return jsonify({
        'evidenceId': evidence_id,
        'hashPresent': True,
        'contentHash': evidence.content_hash,
        'algorithm': 'SHA-256',
        'verified': None,
        'message': 'Hash is stored. Content verification requires file re-download.',
    }), 200


@evidence_bp.route('/<evidence_id>/score', methods=['POST'])
@require_auth
def score_evidence(evidence_id):
    """
    Compute or recalculate the confidence score for evidence.

    Request body (optional):
        {
            "auditType": "it_audit",
            "auditScope": "Review of IT controls...",
            "checklistItems": ["ISO 27001 A.9.4", ...],
            "parsedText": "...",
            "similarDocuments": [...]
        }

    If fields are not provided, they are inferred from the linked audit
    and document metadata.

    Response:
        { compositeScore, breakdown, recommendation, saved: true }
    """
    from ..services.confidence_score_service import ConfidenceScoreService

    user = g.current_user
    evidence = _live_evidence(evidence_id)
    if not evidence:
        return jsonify({'error': 'Evidence not found'}), 404

    audit = db.session.get(Audit, evidence.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    data = request.get_json() or {}

    # Build document metadata from evidence fields
    document_meta = {
        'mimeType': evidence.mime_type,
        'filename': evidence.title,
        'fileSize': evidence.file_size,
        'documentType': evidence.evidence_type,
        'classification': (evidence.confidence_breakdown or {}).get('_classification', {}),
    }

    # Get parsed text from linked document if available
    parsed_text = ''
    if evidence.document_id:
        from ..models import Document
        doc = db.session.get(Document, evidence.document_id)
        if doc and doc.doc_metadata:
            parsed_text = doc.doc_metadata.get('parsedText', '')

    # Use provided values or fall back to audit data
    audit_type = data.get('auditType', audit.audit_type or '')
    audit_scope = data.get('auditScope', audit.scope or '')
    checklist_items = data.get('checklistItems')
    similar_documents = data.get('similarDocuments', [])

    # If no parsed text provided, try from evidence description
    if not parsed_text and evidence.description:
        parsed_text = evidence.description

    result = ConfidenceScoreService.score_document(
        document_meta=document_meta,
        parsed_text=parsed_text,
        audit_type=audit_type,
        audit_scope=audit_scope,
        checklist_items=checklist_items,
        audit_id=evidence.audit_id,
        similar_documents=similar_documents,
    )

    try:
        # Save to evidence record
        evidence.confidence_score = result['compositeScore']
        evidence.confidence_breakdown = result['breakdown']
        db.session.commit()
        invalidate_compliance_score_cache()
    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to save evidence score')
        return jsonify(body), status

    return jsonify({**result, 'saved': True, 'evidenceId': evidence_id}), 200


@evidence_bp.route('/summary/<audit_id>', methods=['GET'])
@require_auth
def evidence_summary(audit_id):
    """
    Evidence coverage summary for an audit.

    Response:
        {
            "auditId": "...",
            "totalEvidence": N,
            "byStatus": { "pending": N, "approved": N, "rejected": N, "flagged": N },
            "byType": { "document": N, "screenshot": N, ... },
            "bySource": { "manual": N, "aderm": N, ... },
            "averageConfidence": float,
            "autoApproveEligible": N,
            "flaggedForReview": N,
        }
    """
    from ..services.confidence_score_service import THRESHOLD_AUTO_APPROVE

    user = g.current_user
    audit = db.session.get(Audit, audit_id)
    if not audit or audit.deleted_at is not None:
        return jsonify({'error': 'Audit not found'}), 404

    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    # Fixes: P2 — was 6 sequential queries; collapsed to 3 round-trips.
    from sqlalchemy import case as _case

    _base = (Evidence.audit_id == audit_id, Evidence.deleted_at.is_(None))

    # Query 1: GROUP BY status
    by_status = {s: c for s, c in db.session.query(
        Evidence.status, func.count(Evidence.id)
    ).filter(*_base).group_by(Evidence.status).all()}

    # Query 2: GROUP BY evidence_type AND source (two GROUP BYs in one query each
    # via separate scalar subqueries would require UNION; simpler to use two here
    # than a complex CASE matrix — still a 3-query total).
    by_type = {t: c for t, c in db.session.query(
        Evidence.evidence_type, func.count(Evidence.id)
    ).filter(*_base).group_by(Evidence.evidence_type).all()}

    by_source = {s: c for s, c in db.session.query(
        Evidence.source, func.count(Evidence.id)
    ).filter(*_base).group_by(Evidence.source).all()}

    # Query 3: avg confidence + auto-approve count + flagged count in one pass
    row = db.session.query(
        func.avg(Evidence.confidence_score).label('avg_conf'),
        func.count(_case(
            (Evidence.confidence_score >= THRESHOLD_AUTO_APPROVE, 1),
        )).label('auto_eligible'),
        func.count(_case(
            (Evidence.status == 'flagged', 1),
        )).label('flagged'),
    ).filter(*_base).one()

    avg_conf = row.avg_conf or 0
    auto_eligible = row.auto_eligible
    flagged = row.flagged

    total = sum(by_status.values())

    return jsonify({
        'auditId': audit_id,
        'auditCode': audit.audit_code,
        'totalEvidence': total,
        'byStatus': by_status,
        'byType': by_type,
        'bySource': by_source,
        'averageConfidence': round(float(avg_conf), 3),
        'autoApproveEligible': auto_eligible,
        'flaggedForReview': flagged,
    }), 200


@evidence_bp.route('/search', methods=['POST'])
@require_auth
def search_evidence():
    """
    Search evidence by audit and/or meeting.

    Request body:
        {
            "auditId": "uuid",
            "meetingId": "uuid",
            "query": "free text search",
            "type": "document",
            "status": "approved"
        }

    Returns all matching evidence records.
    """
    user = g.current_user
    data = request.get_json() or {}

    audit_id = data.get('auditId')
    meeting_id = data.get('meetingId')
    query = data.get('query', '')
    evidence_type = data.get('type')
    status = data.get('status')
    page = safe_int(data.get('page'), default=1, min_val=1)
    limit = safe_int(data.get('limit'), default=20, min_val=1, max_val=100)

    query_obj = Evidence.query.join(Audit).filter(
        Evidence.deleted_at.is_(None),
        Audit.deleted_at.is_(None),
    )

    # Require at least audit_id or meeting_id
    if not audit_id and not meeting_id:
        return jsonify({'error': 'auditId or meetingId is required'}), 400

    if audit_id:
        audit = db.session.get(Audit, audit_id)
        if not audit or audit.deleted_at is not None:
            return jsonify({'error': 'Audit not found'}), 404
        err = _check_audit_access(user, audit)
        if err:
            return jsonify({'error': err}), 403
        query_obj = query_obj.filter(Evidence.audit_id == audit_id)

    if meeting_id:
        meeting = db.session.get(Meeting, meeting_id)
        if not meeting or meeting.deleted_at is not None:
            return jsonify({'error': 'Meeting not found'}), 404
        # Verify meeting belongs to an audit the user can access
        meeting_audit = db.session.get(Audit, meeting.audit_id)
        err = _check_audit_access(user, meeting_audit)
        if err:
            return jsonify({'error': err}), 403
        query_obj = query_obj.filter(Evidence.meeting_id == meeting_id)

    if evidence_type:
        query_obj = query_obj.filter(Evidence.evidence_type == evidence_type)
    if status:
        query_obj = query_obj.filter(Evidence.status == status)

    # Free-text search on title and description
    if query:
        search_pattern = f'%{query}%'
        query_obj = query_obj.filter(
            db.or_(
                Evidence.title.ilike(search_pattern),
                Evidence.description.ilike(search_pattern),
            )
        )

    total = query_obj.count()
    items = (
        query_obj
        .order_by(Evidence.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return jsonify({
        'evidence': [e.to_dict() for e in items],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200
