"""
Learning API endpoints
Continuous learning and analytics after audit completion
"""
import logging
from flask import Blueprint, request, jsonify, g
from sqlalchemy import or_

from ..models import Audit
from ..middleware.auth import require_auth
from ..services.learning_service import LearningService
from ..constants import UserRole
from .access import audit_access_denied, can_access_audit

logger = logging.getLogger(__name__)

learning_bp = Blueprint('learning', __name__)


def _load_accessible_audit(audit_id):
    audit = Audit.query.filter(Audit.id == audit_id, Audit.deleted_at.is_(None)).first()
    if not audit:
        return None, (jsonify({'error': 'Audit not found'}), 404)
    if not can_access_audit(getattr(g, 'current_user', None), audit):
        return None, audit_access_denied()
    return audit, None


def _requested_department() -> str | None:
    department = request.args.get('department')
    user = g.current_user
    if user.role == UserRole.AUDIT_HEAD:
        if department and department != user.department:
            return None
        return user.department
    if user.role == UserRole.AUDITOR:
        return None
    return department


def _scope_audit_query(query):
    user = g.current_user
    if user.role == UserRole.SUPER_ADMIN:
        department = request.args.get('department')
        return query.filter(Audit.department == department) if department else query
    if user.role == UserRole.AUDIT_HEAD:
        return query.filter(Audit.department == user.department)
    return query.filter(or_(Audit.assigned_to == user.id, Audit.created_by == user.id))


def _scope_finding_query(query):
    return _scope_audit_query(query).filter(Audit.deleted_at.is_(None))


# ── Feedback Loop Endpoints ─────────────────────────────────────────


@learning_bp.route('/insights/<audit_id>', methods=['GET'])
@require_auth
def get_audit_insights(audit_id):
    """Get comprehensive insights from a completed audit."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error
    result = LearningService.generate_audit_insights(audit_id)
    return jsonify(result)


@learning_bp.route('/push/prerat/<audit_id>', methods=['POST'])
@require_auth
def push_to_prerat(audit_id):
    """Push audit insights to PreRat."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error
    result = LearningService.push_to_prerat(audit_id)
    return jsonify(result)


@learning_bp.route('/push/arat/<audit_id>', methods=['POST'])
@require_auth
def push_to_arat(audit_id):
    """Push audit insights to ARat."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error
    result = LearningService.push_to_arat(audit_id)
    return jsonify(result)


@learning_bp.route('/push/all/<audit_id>', methods=['POST'])
@require_auth
def push_to_all(audit_id):
    """Push insights to both PreRat and ARat."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error
    result = LearningService.push_to_all(audit_id)
    return jsonify(result)


@learning_bp.route('/auto-sync/<audit_id>', methods=['POST'])
@require_auth
def auto_sync_on_completion(audit_id):
    """
    Automatically sync insights when audit is marked completed.
    This should be called when audit status changes to 'completed'.
    """
    audit, error = _load_accessible_audit(audit_id)
    if error:
        return error
    
    if audit.status != 'completed':
        return jsonify({'error': 'Audit is not yet completed'}), 400
    
    result = LearningService.push_to_all(audit_id)
    
    return jsonify(result)


# ── Learning Analytics Endpoints ─────────────────────────────────────────


@learning_bp.route('/analytics/trends', methods=['GET'])
@require_auth
def get_risk_trends():
    """Get risk trends over time."""
    from ..models import db

    year = request.args.get('year')
    
    if year:
        try:
            year = int(year)
        except ValueError:
            year = None

    query = _scope_audit_query(Audit.query).filter(
        Audit.status == 'completed',
        Audit.deleted_at.is_(None),
    )
    if year:
        query = query.filter(db.extract('year', Audit.actual_completion_date) == year)

    audits = query.all()
    risk_trends = {'critical': 0, 'high': 0, 'medium': 0, 'low': 0}
    for audit in audits:
        risk_trends[audit.risk_level or 'low'] = risk_trends.get(audit.risk_level or 'low', 0) + 1

    return jsonify({
        'success': True,
        'auditsCount': len(audits),
        'riskDistribution': risk_trends,
        'department': _requested_department(),
        'year': year,
    })


@learning_bp.route('/analytics/recurring-risks', methods=['GET'])
@require_auth
def get_recurring_risks():
    """Identify recurring risks across audits."""
    from ..models import Finding

    query = _scope_finding_query(Finding.query.join(Audit)).filter(
        Finding.status == 'open',
    )
    findings = query.all()

    by_category = {}
    for f in findings:
        cat = f.category or 'uncategorized'
        by_category.setdefault(cat, {'count': 0, 'findings': []})
        by_category[cat]['count'] += 1
        by_category[cat]['findings'].append({
            'title': f.title,
            'severity': f.severity,
        })

    recurring = [{
        'category': cat,
        'count': data['count'],
        'findings': data['findings'][:5],
    } for cat, data in by_category.items() if data['count'] > 1]
    recurring.sort(key=lambda x: x['count'], reverse=True)

    return jsonify({
        'success': True,
        'recurringRisks': recurring[:10],
        'totalCategories': len(recurring),
    })


@learning_bp.route('/analytics/top-risks', methods=['GET'])
@require_auth
def get_top_risks():
    """Get top risks by frequency."""
    from ..models import Finding, Audit
    
    query = _scope_finding_query(Finding.query.join(Audit)).filter(Finding.status == 'open')
    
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
    
    query = _scope_finding_query(Finding.query.join(Audit)).filter(
        Finding.status == 'open',
    ).order_by(Finding.severity.desc())
    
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
    
    completed_audits = _scope_audit_query(Audit.query).filter(
        Audit.status == 'completed',
        Audit.deleted_at.is_(None),
        Audit.actual_completion_date.isnot(None),
    ).order_by(Audit.actual_completion_date.desc()).limit(100).all()
    
    total_findings = sum(a.findings_count or 0 for a in completed_audits)
    total_audits = len(completed_audits)
    
    resolved = _scope_finding_query(Finding.query.join(Audit)).filter(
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
