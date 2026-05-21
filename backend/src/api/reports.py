"""
Reports API endpoints
"""
import logging
from flask import Blueprint, request, jsonify, g, send_file
import io

logger = logging.getLogger(__name__)
from ..models import Report, ReportTemplate, Audit, User, db
from ..middleware.auth import require_auth, require_permission, log_api_access
from ..constants import UserRole, ReportStatus
from ..services.email_service import EmailService
from ._helpers import api_error, invalidate_compliance_score_cache, safe_int
from ..services.export_service import generate_pdf, generate_docx
from .access import audit_access_denied, can_access_audit


reports_bp = Blueprint('reports', __name__)


def _live_report(report_id):
    report = db.session.get(Report, report_id)
    if not report or not report.audit or report.audit.deleted_at is not None:
        return None
    return report


@reports_bp.route('', methods=['GET'])
@require_auth
def get_reports():
    """
    Get reports based on user role

    Query parameters:
        - audit_id: Filter by audit ID
        - status: Filter by status (draft, submitted, approved, rejected)
        - page: Page number
        - limit: Items per page
    """
    user = g.current_user

    # Parse query parameters
    audit_id = request.args.get('audit_id')
    status = request.args.get('status')
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=20, min_val=1, max_val=100)

    # Base query: reports attached to live audits only
    query = Report.query.join(Audit).filter(Audit.deleted_at.is_(None))

    # Role-based filtering
    if user.role == UserRole.AUDITOR:
        # Auditors see only their own reports
        query = query.filter(Report.created_by == user.id)
    elif user.role == UserRole.AUDIT_HEAD:
        # Audit heads see reports from their department
        query = query.filter(Audit.department == user.department)

    # Apply filters
    if audit_id:
        query = query.filter(Report.audit_id == audit_id)
    if status:
        query = query.filter(Report.status == status)

    # Get total count
    total = query.count()

    # Paginate
    reports = query.order_by(Report.created_at.desc())\
        .offset((page - 1) * limit)\
        .limit(limit)\
        .all()

    # Log access
    log_api_access(
        resource_type='reports',
        action='list',
        success=True,
        details={'count': len(reports)}
    )

    return jsonify({
        'reports': [report.to_dict() for report in reports],
        'total': total,
        'page': page,
        'limit': limit
    }), 200


@reports_bp.route('/pending-approvals', methods=['GET'])
@require_permission('reports', 'approve')
def get_pending_approvals():
    """
    Get reports pending approval (Audit Head and Super Admin only)

    Query parameters:
        - page:  Page number (default: 1)
        - limit: Items per page (default: 20, max: 100)
    """
    user = g.current_user
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=20, min_val=1, max_val=100)

    query = Report.query.join(Audit).filter(
        Report.status == ReportStatus.SUBMITTED,
        Audit.deleted_at.is_(None),
    )

    # Audit heads see only their department
    if user.role == UserRole.AUDIT_HEAD:
        query = query.filter(Audit.department == user.department)

    total = query.count()
    reports = (
        query.order_by(Report.submitted_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    # Log access
    log_api_access(
        resource_type='reports',
        action='view_pending_approvals',
        success=True,
        details={'count': len(reports)}
    )

    return jsonify({
        'reports': [report.to_dict() for report in reports],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


# â”€â”€â”€ Report Templates â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@reports_bp.route('/templates', methods=['GET'])
@require_auth
def get_templates():
    """List all report templates (system defaults + custom user-created).

    Templates are a bounded, low-cardinality resource â€” typically < 20 rows.
    A hard cap of 100 prevents an inadvertent full-table scan while remaining
    higher than any realistic template count.
    """
    templates = (
        ReportTemplate.query
        .order_by(ReportTemplate.is_default.desc(), ReportTemplate.name)
        .limit(100)
        .all()
    )
    return jsonify({'templates': [t.to_dict() for t in templates], 'total': len(templates)}), 200


@reports_bp.route('/templates', methods=['POST'])
@require_auth
def create_template():
    """
    Create a custom report template.
    Allowed for: audit_head, super_admin.

    Request body:
        {
            "name": "My Template",
            "description": "...",
            "reportType": "final",
            "sections": ["Introduction", "Findings", "Recommendations"],
            "auditTypes": ["Operational", "IT"]
        }
    """
    user = g.current_user
    if user.role == UserRole.AUDITOR:
        return jsonify({'error': 'Only Audit Heads and Super Admins can create templates'}), 403

    data = request.get_json()
    if not data or not data.get('name'):
        return jsonify({'error': 'Template name is required'}), 400

    try:
        template = ReportTemplate(
            name=data['name'].strip(),
            description=data.get('description', '').strip() or None,
            report_type=data.get('reportType'),
            sections=data.get('sections') or [],
            audit_types=data.get('auditTypes') or [],
            is_default=False,
            created_by=user.id,
        )
        db.session.add(template)
        db.session.commit()
        invalidate_compliance_score_cache()

        log_api_access(
            resource_type='report_templates',
            resource_id=template.id,
            action='create',
            success=True,
            details={'name': template.name}
        )

        return jsonify(template.to_dict()), 201

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to create template'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/templates/<template_id>', methods=['DELETE'])
@require_auth
def delete_template(template_id):
    """Delete a custom template. Creator or super_admin only. System defaults cannot be deleted."""
    user = g.current_user
    template = db.session.get(ReportTemplate, template_id)

    if not template:
        return jsonify({'error': 'Template not found'}), 404

    if template.is_default:
        return jsonify({'error': 'System default templates cannot be deleted'}), 403

    if template.created_by != user.id and user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'You do not have permission to delete this template'}), 403

    try:
        db.session.delete(template)
        db.session.commit()
        invalidate_compliance_score_cache()
        log_api_access(
            resource_type='report_templates',
            resource_id=template_id,
            action='delete',
            success=True
        )
        return jsonify({'message': 'Template deleted'}), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to delete template'); return jsonify(body), status  # Fixes: S5


# â”€â”€â”€ Reports â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

@reports_bp.route('/<report_id>', methods=['GET'])
@require_auth
def get_report(report_id):
    """Get single report by ID"""
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    if not can_access_audit(user, report.audit):
        return audit_access_denied()
    if user.role == UserRole.AUDITOR and report.created_by != user.id:
        return jsonify({'error': 'You do not have permission to view this report'}), 403

    # Log access
    log_api_access(
        resource_type='reports',
        resource_id=report_id,
        action='read',
        success=True
    )

    return jsonify(report.to_dict(include_content=True)), 200


@reports_bp.route('', methods=['POST'])
@require_permission('reports', 'generate')
def create_report():
    """
    Create new report

    Request body:
        {
            "auditId": "audit_uuid",
            "title": "Q4 Audit Report",
            "reportType": "final",
            "content": "...",
            "executiveSummary": "...",
            "findings": [...],
            "recommendations": [...]
        }
    """
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        user = g.current_user

        # Validate required fields
        required_fields = ['auditId', 'title', 'reportType']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Field "{field}" is required'}), 400

        # Verify audit exists and user has access
        audit = db.session.get(Audit, data['auditId'])
        if not audit or audit.deleted_at is not None:
            return jsonify({'error': 'Audit not found'}), 404

        if not can_access_audit(user, audit):
            return audit_access_denied()

        # Resolve template if provided â€” pre-populate sections into metadata
        template_id = data.get('templateId')
        template_meta = None
        if template_id:
            tpl = db.session.get(ReportTemplate, template_id)
            if tpl:
                template_meta = {
                    'templateId': tpl.id,
                    'templateName': tpl.name,
                    'sections': tpl.sections or [],
                }

        # Create report
        report = Report(
            title=data['title'],
            report_type=data['reportType'],
            audit_id=data['auditId'],
            created_by=user.id,
            content=data.get('content'),
            executive_summary=data.get('executiveSummary'),
            findings=data.get('findings'),
            recommendations=data.get('recommendations'),
            report_metadata=template_meta or data.get('metadata'),
        )

        db.session.add(report)
        db.session.commit()
        invalidate_compliance_score_cache()

        # Log creation
        log_api_access(
            resource_type='reports',
            resource_id=report.id,
            action='create',
            success=True,
            details={'report_type': report.report_type}
        )

        return jsonify(report.to_dict(include_content=True)), 201

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to create report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>', methods=['PUT'])
@require_auth
def update_report(report_id):
    """Update report (only creator or admin)"""
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    if not can_access_audit(user, report.audit):
        return audit_access_denied()
    if user.role == UserRole.AUDITOR and report.created_by != user.id:
        return jsonify({'error': 'Only the report creator can update this report'}), 403

    # Cannot update approved reports
    if report.status == ReportStatus.APPROVED:
        return jsonify({'error': 'Cannot update an approved report'}), 400

    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        # Update allowed fields
        if 'title' in data:
            report.title = data['title']
        if 'content' in data:
            report.content = data['content']
        if 'executiveSummary' in data:
            report.executive_summary = data['executiveSummary']
        if 'findings' in data:
            report.findings = data['findings']
        if 'recommendations' in data:
            report.recommendations = data['recommendations']
        if 'metadata' in data:
            report.report_metadata = data['metadata']

        db.session.commit()
        invalidate_compliance_score_cache()

        # Log update
        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='update',
            success=True
        )

        return jsonify(report.to_dict(include_content=True)), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to update report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>', methods=['DELETE'])
@require_auth
def delete_report(report_id):
    """Delete a draft report (only creator or admin)"""
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    if not can_access_audit(user, report.audit):
        return audit_access_denied()
    if user.role == UserRole.AUDITOR and report.created_by != user.id:
        return jsonify({'error': 'Only the report creator can delete this report'}), 403

    if report.status not in (ReportStatus.DRAFT, 'draft'):
        return jsonify({'error': 'Only draft reports can be deleted'}), 400

    try:
        db.session.delete(report)
        db.session.commit()
        invalidate_compliance_score_cache()

        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='delete',
            success=True
        )

        return jsonify({'message': 'Report deleted'}), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to delete report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>/submit', methods=['POST'])
@require_auth
def submit_report(report_id):
    """Submit report for approval"""
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    # Only creator can submit
    if report.created_by != user.id:
        return jsonify({'error': 'Only the report creator can submit it for approval'}), 403

    # Check status
    if report.status != ReportStatus.DRAFT:
        return jsonify({'error': f'Cannot submit report with status: {report.status}'}), 400

    try:
        report.submit_for_approval()
        db.session.commit()
        invalidate_compliance_score_cache()

        # Log submission
        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='submit',
            success=True
        )

        # Notify all audit heads in the department
        audit = report.audit
        if audit:
            heads = User.query.filter_by(
                role=UserRole.AUDIT_HEAD,
                department=audit.department,
                is_active=True,
            ).all()
            for head in heads:
                try:
                    EmailService.send_report_approval_request(report.id, head.id)
                except Exception:
                    pass

        return jsonify({
            'message': 'Report submitted for approval successfully',
            'report': report.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to submit report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>/approve', methods=['POST'])
@require_permission('reports', 'approve')
def approve_report(report_id):
    """
    Approve report (Audit Head and Super Admin only)

    Request body (optional):
        {
            "comments": "Approval comments"
        }
    """
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    # Check status
    if report.status != ReportStatus.SUBMITTED:
        return jsonify({'error': f'Cannot approve report with status: {report.status}'}), 400
    if report.created_by == user.id and user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Report creators cannot approve their own reports'}), 403

    # Audit heads can only approve reports from their department
    if user.role == UserRole.AUDIT_HEAD:
        audit = report.audit
        if audit.department != user.department:
            return jsonify({'error': 'You can only approve reports from your department'}), 403

    data = request.get_json(silent=True) or {}

    try:
        report.approve(user.id)
        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='approve',
            success=True,
            details={'comments': data.get('comments')},
            raise_on_error=True,
        )
        db.session.commit()
        invalidate_compliance_score_cache()

        report_data = report.to_dict()

        try:
            EmailService.send_report_approved(report.id)
        except Exception:
            pass

        try:
            from ..services.learning_service import LearningService
            LearningService.push_to_all(report.audit_id)
            logger.info(f'Learning insights synced for audit {report.audit_id} after report approval')
        except Exception as e:
            logger.warning(f'Failed to sync learning insights: {e}')

        return jsonify({
            'message': 'Report approved successfully',
            'report': report_data,
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to approve report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>/reject', methods=['POST'])
@require_permission('reports', 'approve')
def reject_report(report_id):
    """
    Reject report (Audit Head and Super Admin only)

    Request body:
        {
            "reason": "Rejection reason"
        }
    """
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    # Check status
    if report.status != ReportStatus.SUBMITTED:
        return jsonify({'error': f'Cannot reject report with status: {report.status}'}), 400
    if report.created_by == user.id and user.role != UserRole.SUPER_ADMIN:
        return jsonify({'error': 'Report creators cannot reject their own reports'}), 403

    # Audit heads can only reject reports from their department
    if user.role == UserRole.AUDIT_HEAD:
        audit = report.audit
        if audit.department != user.department:
            return jsonify({'error': 'You can only reject reports from your department'}), 403

    data = request.get_json(silent=True)

    if not data or 'reason' not in data:
        return jsonify({'error': 'Rejection reason is required'}), 400

    try:
        report.reject(user.id, data['reason'])
        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='reject',
            success=True,
            details={'reason': data['reason']},
            raise_on_error=True,
        )
        db.session.commit()
        invalidate_compliance_score_cache()

        try:
            EmailService.send_report_rejected(report.id)
        except Exception:
            pass

        return jsonify({
            'message': 'Report rejected',
            'report': report.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        body, status = api_error(e, 'Failed to reject report'); return jsonify(body), status  # Fixes: S5


@reports_bp.route('/<report_id>/export', methods=['GET'])
@require_auth
def export_report(report_id):
    """
    Export report as PDF or DOCX.

    Query parameters:
        - format: 'pdf' (default) or 'docx'
    """
    user = g.current_user
    report = _live_report(report_id)

    if not report:
        return jsonify({'error': 'Report not found'}), 404

    audit = report.audit
    if not can_access_audit(user, audit):
        return audit_access_denied()
    if user.role == UserRole.AUDITOR and report.created_by != user.id:
        return jsonify({'error': 'Permission denied'}), 403

    fmt = request.args.get('format', 'pdf').lower()
    if fmt not in ('pdf', 'docx'):
        return jsonify({'error': 'format must be pdf or docx'}), 400

    safe_title = ''.join(c if c.isalnum() or c in '-_ ' else '_' for c in report.title)[:60]
    audit_code = audit.audit_code if audit else 'REPORT'
    filename = f"{audit_code}_{safe_title}.{fmt}"

    try:
        if fmt == 'pdf':
            data = generate_pdf(report)
            mimetype = 'application/pdf'
        else:
            data = generate_docx(report)
            mimetype = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'

        log_api_access(
            resource_type='reports',
            resource_id=report_id,
            action='export',
            success=True,
            details={'format': fmt}
        )

        return send_file(
            io.BytesIO(data),
            mimetype=mimetype,
            as_attachment=True,
            download_name=filename,
        )

    except Exception as e:
        body, status = api_error(e, 'Export failed')
        return jsonify(body), status
