"""
Findings API endpoints.

Findings are discrete control gaps, risks, or observations raised during
an audit. Each finding tracks severity, status, owner, and remediation deadline.
"""
from flask import Blueprint, request, jsonify, g
from sqlalchemy.orm import joinedload
from ..models import Finding, Audit, db
from ..middleware.auth import require_auth, require_role, log_api_access
from ..constants import UserRole, FindingSeverity, FindingStatus
from ..schemas import CreateFindingSchema
from ._helpers import api_error, invalidate_compliance_score_cache, safe_int
from ..services.email_service import EmailService

findings_bp = Blueprint('findings', __name__)

_VALID_SEVERITIES = [s.value for s in FindingSeverity]
_VALID_STATUSES = [s.value for s in FindingStatus]


def _check_audit_access(user, audit) -> str | None:
    """Return an error string if user cannot access the audit, else None."""
    if user.role == UserRole.AUDITOR and audit.assigned_to != user.id:
        return 'You do not have access to this audit'
    if user.role == UserRole.AUDIT_HEAD and audit.department != user.department:
        return 'You do not have access to this audit'
    return None


@findings_bp.route('', methods=['GET'])
@require_auth
def list_findings():
    """
    List findings with optional filters.

    Query params: audit_id, severity, status, owner_id, page, limit
    """
    user = g.current_user
    audit_id = request.args.get('audit_id')
    severity = request.args.get('severity')
    status = request.args.get('status')
    owner_id = request.args.get('owner_id')
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=20, min_val=1, max_val=100)

    query = Finding.query

    # Role-based scoping
    if user.role == UserRole.AUDITOR:
        query = query.join(Audit).filter(Audit.assigned_to == user.id)
    elif user.role == UserRole.AUDIT_HEAD:
        query = query.join(Audit).filter(Audit.department == user.department)

    if audit_id:
        query = query.filter(Finding.audit_id == audit_id)
    if severity:
        query = query.filter(Finding.severity == severity)
    if status:
        query = query.filter(Finding.status == status)
    if owner_id:
        query = query.filter(Finding.owner_id == owner_id)

    total = query.count()
    findings = (
        query
        # Eager-load owner to avoid N+1: Finding.to_dict() always reads
        # owner.first_name / owner.last_name for every row in the list.
        .options(joinedload(Finding.owner))
        .order_by(Finding.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    # Log critical-finding list reads for non-repudiation (ISO 27001 / PCI DSS).
    # Logged whenever the caller explicitly requested critical severity OR the
    # result set happens to contain critical findings.
    has_critical = severity == FindingSeverity.CRITICAL or any(
        f.severity == FindingSeverity.CRITICAL for f in findings
    )
    if has_critical:
        log_api_access(
            resource_type='findings',
            action='read',
            success=True,
            details={
                'filter_severity': severity,
                'filter_audit_id': audit_id,
                'critical_in_results': sum(1 for f in findings if f.severity == FindingSeverity.CRITICAL),
                'total_results': len(findings),
            },
        )

    return jsonify({
        'findings': [f.to_dict() for f in findings],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


@findings_bp.route('/<finding_id>', methods=['GET'])
@require_auth
def get_finding(finding_id):
    """Get a single finding by ID."""
    user = g.current_user
    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404

    audit = db.session.get(Audit, finding.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        log_api_access(
            resource_type='findings',
            resource_id=finding_id,
            action='read',
            success=False,
            details={'reason': 'no_audit_access', 'audit_id': finding.audit_id},
        )
        return jsonify({'error': err}), 403

    # Log all critical-finding reads for non-repudiation.
    if finding.severity == FindingSeverity.CRITICAL:
        log_api_access(
            resource_type='findings',
            resource_id=finding_id,
            action='read',
            success=True,
            details={'severity': finding.severity, 'audit_id': finding.audit_id},
        )

    return jsonify(finding.to_dict()), 200


@findings_bp.route('', methods=['POST'])
@require_auth
def create_finding():
    """
    Create a new finding.

    Required: auditId, title, severity
    Optional: description, category, controlReference, ownerId,
              remediationDeadline (YYYY-MM-DD), remediationNotes
    """
    user = g.current_user
    raw = request.get_json()
    if not raw:
        return jsonify({'error': 'Request body required'}), 400

    from marshmallow import ValidationError as _VE
    try:
        data = CreateFindingSchema().load(raw)
    except _VE as exc:
        return jsonify({'error': 'Validation failed', 'details': exc.messages}), 422

    audit = db.session.get(Audit, data['auditId'])
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404

    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    try:
        finding = Finding(
            audit_id=data['auditId'],
            title=data['title'],
            description=data.get('description'),
            severity=data['severity'],
            status=FindingStatus.OPEN,
            category=data.get('category'),
            control_reference=data.get('controlReference'),
            owner_id=data.get('ownerId'),
            remediation_deadline=data.get('remediationDeadline'),
            remediation_notes=data.get('remediationNotes'),
            created_by=user.id,
        )
        db.session.add(finding)

        # Keep audit findings_count in sync
        audit.findings_count = (audit.findings_count or 0) + 1
        db.session.commit()
        invalidate_compliance_score_cache()

        log_api_access(
            resource_type='findings',
            resource_id=finding.id,
            action='create',
            success=True,
            details={'audit_id': finding.audit_id, 'severity': finding.severity},
        )

        # Alert audit heads on critical/high findings
        if finding.severity in (FindingSeverity.CRITICAL, FindingSeverity.HIGH):
            try:
                EmailService.send_high_risk_finding(finding.id)
            except Exception:
                pass

        return jsonify(finding.to_dict()), 201

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to create finding'); return jsonify(body), status  # Fixes: S5


@findings_bp.route('/<finding_id>', methods=['PUT'])
@require_auth
def update_finding(finding_id):
    """Update a finding (creator, assigned auditor, or higher roles)."""
    user = g.current_user
    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404

    audit = db.session.get(Audit, finding.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    try:
        if 'title' in data:
            finding.title = data['title']
        if 'description' in data:
            finding.description = data['description']
        if 'severity' in data:
            if data['severity'] not in _VALID_SEVERITIES:
                return jsonify({'error': f'severity must be one of {_VALID_SEVERITIES}'}), 400
            finding.severity = data['severity']
        if 'status' in data:
            if data['status'] not in _VALID_STATUSES:
                return jsonify({'error': f'status must be one of {_VALID_STATUSES}'}), 400
            finding.status = data['status']
        if 'category' in data:
            finding.category = data['category']
        if 'controlReference' in data:
            finding.control_reference = data['controlReference']
        if 'ownerId' in data:
            finding.owner_id = data['ownerId']
        if 'remediationDeadline' in data:
            finding.remediation_deadline = data['remediationDeadline']
        if 'remediationNotes' in data:
            finding.remediation_notes = data['remediationNotes']

        db.session.commit()
        invalidate_compliance_score_cache()

        log_api_access(resource_type='findings', resource_id=finding_id, action='update', success=True)
        return jsonify(finding.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to update finding'); return jsonify(body), status  # Fixes: S5


@findings_bp.route('/<finding_id>/resolve', methods=['POST'])
@require_auth
def resolve_finding(finding_id):
    """Mark a finding as resolved."""
    user = g.current_user
    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404

    audit = db.session.get(Audit, finding.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    if finding.status == FindingStatus.CLOSED:
        return jsonify({'error': 'Finding is already closed'}), 400

    try:
        finding.resolve()
        db.session.commit()
        invalidate_compliance_score_cache()
        log_api_access(resource_type='findings', resource_id=finding_id, action='resolve', success=True)
        return jsonify(finding.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to resolve finding'); return jsonify(body), status  # Fixes: S5


@findings_bp.route('/<finding_id>/close', methods=['POST'])
@require_auth
def close_finding(finding_id):
    """Close a finding (audit_head or super_admin only)."""
    user = g.current_user
    if user.role not in (UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN):
        return jsonify({'error': 'Only audit heads and super admins can close findings'}), 403

    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404
    audit = db.session.get(Audit, finding.audit_id)
    err = _check_audit_access(user, audit)
    if err:
        return jsonify({'error': err}), 403

    try:
        finding.close()
        db.session.commit()
        invalidate_compliance_score_cache()
        log_api_access(resource_type='findings', resource_id=finding_id, action='close', success=True)
        return jsonify(finding.to_dict()), 200
    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to close finding'); return jsonify(body), status  # Fixes: S5


@findings_bp.route('/<finding_id>', methods=['DELETE'])
@require_role([UserRole.SUPER_ADMIN])
def delete_finding(finding_id):
    """Delete a finding (super_admin only)."""
    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404

    try:
        audit = db.session.get(Audit, finding.audit_id)
        db.session.delete(finding)

        # Keep audit findings_count in sync
        if audit and audit.findings_count and audit.findings_count > 0:
            audit.findings_count -= 1

        db.session.commit()
        invalidate_compliance_score_cache()
        log_api_access(resource_type='findings', resource_id=finding_id, action='delete', success=True)
        return jsonify({'message': 'Finding deleted'}), 200
    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to delete finding'); return jsonify(body), status  # Fixes: S5


# â”€â”€ AI Draft Findings â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@findings_bp.route('/draft/generate', methods=['POST'])
@require_auth
def generate_draft_findings():
    """
    Generate AI-synthesized draft findings for an audit.

    Pulls evidence from:
    - Evidence Vault (approved evidence items)
    - PreRat (risk insights and recommendations)
    - Document analysis (AI-classified documents)
    - Audit metadata

    Returns findings in 5C structure: Criteria, Condition, Cause, Consequence, Recommendation.

    Request body:
        {
            "auditId": "uuid",
            "maxFindings": 5  // optional, default 5
        }

    Response:
        { success, findings: [{ title, criteria, condition, cause, consequence,
          recommendation, severity, category, controlReference }], count, generatedAt }
    """
    from ..services.draft_findings_generator import DraftFindingsGenerator

    user = g.current_user
    data = request.get_json() or {}
    audit_id = data.get('auditId')

    if not audit_id:
        return jsonify({'error': 'auditId is required'}), 400

    audit = db.session.get(Audit, audit_id)
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404

    # Check access
    if user.role == UserRole.AUDITOR and audit.assigned_to != user.id:
        return jsonify({'error': 'You do not have access to this audit'}), 403
    if user.role == UserRole.AUDIT_HEAD and audit.department != user.department:
        return jsonify({'error': 'You do not have access to this audit'}), 403

    max_findings = min(int(data.get('maxFindings', 5)), 20)

    result = DraftFindingsGenerator.generate_draft_findings(audit_id, max_findings)

    if not result.get('success'):
        return jsonify(result), 500

    log_api_access(
        resource_type='findings',
        action='draft_generate',
        resource_id=audit_id,
        success=True,
        details={'count': result['count'], 'modelUsed': result['modelUsed']},
    )

    return jsonify(result), 200


@findings_bp.route('/draft/<finding_id>/promote', methods=['POST'])
@require_auth
def promote_draft_to_finding(finding_id):
    """
    This endpoint exists for compatibility â€” findings created via the draft
    generator are normal findings with a _isDraft flag in the description.
    There is no separate draft finding model; all findings are created as OPEN.

    The frontend handles the draftâ†’official transition via the _isDraft flag.
    """
    # Just return the finding â€” it's already a real finding
    user = g.current_user
    finding = db.session.get(Finding, finding_id)
    if not finding:
        return jsonify({'error': 'Finding not found'}), 404

    audit = db.session.get(Audit, finding.audit_id)
    if audit:
        if user.role == UserRole.AUDITOR and audit.assigned_to != user.id:
            return jsonify({'error': 'Access denied'}), 403
        if user.role == UserRole.AUDIT_HEAD and audit.department != user.department:
            return jsonify({'error': 'Access denied'}), 403

    return jsonify(finding.to_dict()), 200
