"""
Learning API endpoints
Continuous learning and analytics after audit completion
"""
import logging
from flask import Blueprint, request, jsonify
from ..models import Audit
from ..middleware.auth import require_auth
from ..services.learning_service import LearningService, LearningAnalytics

logger = logging.getLogger(__name__)

learning_bp = Blueprint('learning', __name__)


# ── Feedback Loop Endpoints ─────────────────────────────────────────


@learning_bp.route('/insights/<audit_id>', methods=['GET'])
@require_auth
def get_audit_insights(audit_id):
    """Get comprehensive insights from a completed audit."""
    result = LearningService.generate_audit_insights(audit_id)
    return jsonify(result)


@learning_bp.route('/push/prerat/<audit_id>', methods=['POST'])
@require_auth
def push_to_prerat(audit_id):
    """Push audit insights to PreRat."""
    result = LearningService.push_to_prerat(audit_id)
    return jsonify(result)


@learning_bp.route('/push/arat/<audit_id>', methods=['POST'])
@require_auth
def push_to_arat(audit_id):
    """Push audit insights to ARat."""
    result = LearningService.push_to_arat(audit_id)
    return jsonify(result)


@learning_bp.route('/push/all/<audit_id>', methods=['POST'])
@require_auth
def push_to_all(audit_id):
    """Push insights to both PreRat and ARat."""
    result = LearningService.push_to_all(audit_id)
    return jsonify(result)


@learning_bp.route('/auto-sync/<audit_id>', methods=['POST'])
@require_auth
def auto_sync_on_completion(audit_id):
    """
    Automatically sync insights when audit is marked completed.
    This should be called when audit status changes to 'completed'.
    """
    audit = Audit.query.get(audit_id)
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404
    
    if audit.status != 'completed':
        return jsonify({'error': 'Audit is not yet completed'}), 400
    
    result = LearningService.push_to_all(audit_id)
    
    return jsonify(result)


# ── Learning Analytics Endpoints ─────────────────────────────────────────


@learning_bp.route('/analytics/trends', methods=['GET'])
@require_auth
def get_risk_trends():
    """Get risk trends over time."""
    department = request.args.get('department')
    year = request.args.get('year')
    
    if year:
        try:
            year = int(year)
        except ValueError:
            year = None
    
    result = LearningAnalytics.get_risk_trends(department, year)
    return jsonify(result)


@learning_bp.route('/analytics/recurring-risks', methods=['GET'])
@require_auth
def get_recurring_risks():
    """Identify recurring risks across audits."""
    department = request.args.get('department')
    
    result = LearningAnalytics.get_recurring_risks(department)
    return jsonify(result)


@learning_bp.route('/analytics/top-risks', methods=['GET'])
@require_auth
def get_top_risks():
    """Get top risks by frequency."""
    from ..models import Finding, Audit
    
    department = request.args.get('department')
    
    query = Finding.query.join(Audit).filter(Finding.status == 'open')
    
    if department:
        query = query.filter(Audit.department == department)
    
    findings = query.order_by(Finding.severity.desc()).limit(50).all()
    
    by_severity = {'critical': [], 'high': [], 'medium': [], 'low': []}
    for f in findings:
        by_severity[f.severity].append({
            'id': f.id,
            'title': f.title,
            'category': f.category,
            'auditId': f.audit_id,
        })
    
    return jsonify({
        'success': True,
        'topRisks': {
            'critical': by_severity['critical'][:10],
            'high': by_severity['high'][:10],
            'medium': by_severity['medium'][:10],
            'low': by_severity['low'][:10],
        },
        'totalOpen': len(findings),
    })


@learning_bp.route('/analytics/recommendations', methods=['GET'])
@require_auth
def get_recommendations():
    """Get recommendations based on learning."""
    from ..models import Finding, Audit
    
    department = request.args.get('department')
    
    query = Finding.query.join(Audit).filter(
        Finding.status == 'open',
    ).order_by(Finding.severity.desc())
    
    if department:
        query = query.filter(Audit.department == department)
    
    findings = query.limit(100).all()
    
    recommendations = []
    for f in findings:
        recommendations.append({
            'id': f.id,
            'title': f.title,
            'severity': f.severity,
            'controlReference': f.control_reference,
            'owner': f.owner_name,
        })
    
    return jsonify({
        'success': True,
        'recommendations': recommendations,
        'count': len(recommendations),
    })


@learning_bp.route('/analytics/impact', methods=['GET'])
@require_auth
def get_learning_impact():
    """
    Track what percentage of recommendations made it into the next audit cycle.
    """
    from ..models import Audit, Finding
    
    completed_audits = Audit.query.filter(
        Audit.status == 'completed',
        Audit.actual_completion_date.isnot(None),
    ).order_by(Audit.actual_completion_date.desc()).limit(100).all()
    
    total_findings = sum(a.findings_count or 0 for a in completed_audits)
    total_audits = len(completed_audits)
    
    resolved = Finding.query.filter(
        Finding.status.in_(['resolved', 'closed']),
    ).count()
    
    return jsonify({
        'success': True,
        'period': {
            'auditsAnalyzed': total_audits,
            'totalFindings': total_findings,
        },
        'resolution': {
            'resolved': resolved,
            'resolutionRate': round((resolved / total_findings * 100) if total_findings > 0 else 0),
        },
        'averageFindingsPerAudit': round((total_findings / total_audits) if total_audits > 0 else 0),
    })