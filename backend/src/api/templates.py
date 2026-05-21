"""
Template Vault & Report Generation API endpoints
"""
import logging
from flask import Blueprint, request, jsonify, g
from ..models import Audit, TemplateVersion, db
from ..middleware.auth import require_auth, require_role
from ..constants import UserRole
from ..services.template_service import TemplateService, ReportGenerationService
from ._helpers import safe_int
from .access import audit_access_denied, can_access_audit

logger = logging.getLogger(__name__)

templates_bp = Blueprint('templates', __name__)


def _load_accessible_audit(audit_id):
    audit = db.session.get(Audit, audit_id)
    if not audit:
        return None, (jsonify({'error': 'Audit not found'}), 404)
    if not can_access_audit(g.current_user, audit):
        return None, audit_access_denied()
    return audit, None


@templates_bp.route('', methods=['GET'])
@require_auth
def list_templates():
    """List all templates."""
    report_type = request.args.get('report_type')
    audit_type = request.args.get('audit_type')
    
    result = TemplateService.list_templates(report_type, audit_type)
    return jsonify(result)


@templates_bp.route('', methods=['POST'])
@require_auth
@require_role([UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN])
def create_template():
    """Create a new template."""
    data = request.get_json(silent=True) or {}
    
    if not data.get('name'):
        return jsonify({'error': 'name is required'}), 400
    
    result = TemplateService.create_template(
        name=data['name'],
        created_by=g.current_user.id,
        report_type=data.get('report_type'),
        description=data.get('description'),
        sections=data.get('sections'),
        audit_types=data.get('audit_types'),
        is_default=data.get('is_default', False),
    )
    
    return jsonify(result), 201


@templates_bp.route('/<template_id>', methods=['GET'])
@require_auth
def get_template(template_id):
    """Get a single template with optional version history."""
    include_versions = request.args.get('include_versions', 'false').lower() == 'true'
    
    result = TemplateService.get_template(template_id, include_versions)
    if not result.get('success'):
        return jsonify(result), 404
    return jsonify(result)


@templates_bp.route('/<template_id>', methods=['PUT'])
@require_auth
@require_role([UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN])
def update_template(template_id):
    """Update a template."""
    data = request.get_json(silent=True) or {}
    
    result = TemplateService.update_template(
        template_id=template_id,
        updated_by=g.current_user.id,
        name=data.get('name'),
        description=data.get('description'),
        sections=data.get('sections'),
        audit_types=data.get('audit_types'),
        is_default=data.get('is_default'),
        content=data.get('content'),
    )
    
    return jsonify(result)


@templates_bp.route('/<template_id>', methods=['DELETE'])
@require_auth
@require_role([UserRole.SUPER_ADMIN])
def delete_template(template_id):
    """Delete a template."""
    result = TemplateService.delete_template(template_id)
    return jsonify(result)


@templates_bp.route('/default', methods=['GET'])
@require_auth
def get_default_template():
    """Get default template for an audit/report type."""
    audit_type = request.args.get('audit_type')
    report_type = request.args.get('report_type')
    
    result = TemplateService.get_default_template(audit_type, report_type)
    return jsonify(result)


@templates_bp.route('/<template_id>/versions', methods=['GET'])
@require_auth
def get_template_versions(template_id):
    """Get version history for a template."""
    versions = TemplateVersion.query.filter_by(
        template_id=template_id
    ).order_by(TemplateVersion.version.desc()).all()
    
    return jsonify({
        'versions': [v.to_dict() for v in versions]
    })


# ── Report Generation Endpoints ─────────────────────────────────────────


@templates_bp.route('/generate/<audit_id>', methods=['POST'])
@require_auth
def generate_report(audit_id):
    """
    Generate a full report using AI.
    
    Request body (optional):
        {
            "template_id": "uuid",
            "include_executive_summary": true
        }
    """
    data = request.get_json(silent=True) or {}
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    result = ReportGenerationService.generate_report(
        audit_id=audit_id,
        template_id=data.get('template_id'),
        include_executive_summary=data.get('include_executive_summary', True),
    )
    
    return jsonify(result)


@templates_bp.route('/executive-summary/<audit_id>', methods=['GET'])
@require_auth
def generate_executive_summary(audit_id):
    """Generate just the executive summary."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    max_words = safe_int(request.args.get('max_words'), default=200, min_val=50, max_val=1000)
    
    result = ReportGenerationService.generate_executive_summary(
        audit_id=audit_id,
        max_words=max_words,
    )
    
    return jsonify(result)


# ── ECAP Forma Integration Endpoints ─────────────────────────────────────


from ..services.ecap_service import ECAPFormaService


@templates_bp.route('/ecap/map/<audit_id>', methods=['POST'])
@require_auth
def map_to_ecap(audit_id):
    """Map findings to ECAP categories using AI."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    result = ECAPFormaService.map_findings_to_ecap(audit_id)
    return jsonify(result)


@templates_bp.route('/ecap/push/<audit_id>', methods=['POST'])
@require_auth
def push_to_forma(audit_id):
    """Push mapped findings to Forma for ECAP generation."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    data = request.get_json(silent=True) or {}
    
    result = ECAPFormaService.push_to_forma(
        audit_id=audit_id,
        mappings=data.get('mappings'),
        template_id=data.get('template_id'),
    )
    
    return jsonify(result)


@templates_bp.route('/ecap/status/<forma_job_id>', methods=['GET'])
@require_auth
def ecap_status(forma_job_id):
    """Get status of ECAP Forma job."""
    result = ECAPFormaService.get_ecap_status(forma_job_id)
    return jsonify(result)


@templates_bp.route('/ecap/categories', methods=['GET'])
@require_auth
def list_ecap_categories():
    """List available ECAP categories."""
    return jsonify({
        'categories': ECAPFormaService.ECAP_CATEGORIES
    })


@templates_bp.route('/connection', methods=['GET'])
@require_auth
def test_forma_connection():
    """Test Forma connection."""
    success, message = ECAPFormaService.test_connection()
    return jsonify({'connected': success, 'message': message})
