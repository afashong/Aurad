"""
Fieldwork API endpoints
Real-time AI assistance during audit fieldwork
"""
import logging
from flask import Blueprint, request, jsonify, g
from ..models import db, Document, Evidence, Audit
from ..middleware.auth import require_auth, require_role
from ..constants import UserRole
from ..services.population_testing_service import (
    PopulationTestingService,
    DocumentAnalysisService,
    FieldworkAssistService,
)
from .access import audit_access_denied, can_access_audit

logger = logging.getLogger(__name__)

fieldwork_bp = Blueprint('fieldwork', __name__)
MAX_TRANSACTION_SAMPLE_SIZE = 5000


def _load_accessible_audit(audit_id):
    audit = db.session.get(Audit, audit_id)
    if not audit:
        return None, (jsonify({'error': 'Audit not found'}), 404)
    if not can_access_audit(g.current_user, audit):
        return None, audit_access_denied()
    return audit, None


def _load_accessible_document(document_id):
    document = db.session.get(Document, document_id)
    if not document:
        return None, (jsonify({'error': 'Document not found'}), 404)
    if document.audit_id:
        _, error = _load_accessible_audit(document.audit_id)
        if error:
            return None, error
    elif document.uploaded_by != g.current_user.id and g.current_user.role != UserRole.SUPER_ADMIN:
        return None, audit_access_denied()
    return document, None


def _load_accessible_evidence(evidence_id):
    evidence = db.session.get(Evidence, evidence_id)
    if not evidence or evidence.deleted_at is not None:
        return None, (jsonify({'error': 'Evidence not found'}), 404)
    _, error = _load_accessible_audit(evidence.audit_id)
    if error:
        return None, error
    return evidence, None


# ── Population Testing Endpoints ─────────────────────────────────────────


@fieldwork_bp.route('/population-test/<audit_id>', methods=['POST'])
@require_auth
def run_population_test(audit_id):
    """
    Run 100% population testing on all transactions.
    
    Request body (optional):
        {
            "test_type": "all|anomaly|compliance|access_rights"
        }
    """
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    data = request.get_json() or {}
    test_type = data.get('test_type', 'all')
    
    result = PopulationTestingService.test_population(audit_id, test_type)
    return jsonify(result)


@fieldwork_bp.route('/population-test/sample/<audit_id>', methods=['GET'])
@require_auth
def get_transaction_sample(audit_id):
    """Get a sample of transactions for quick review."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    raw_sample_size = request.args.get('sample_size')
    if raw_sample_size is None:
        sample_size = 1000
    else:
        try:
            sample_size = int(raw_sample_size)
        except (TypeError, ValueError):
            return jsonify({'error': 'sample_size must be an integer'}), 400
        if sample_size < 1 or sample_size > MAX_TRANSACTION_SAMPLE_SIZE:
            return jsonify({
                'error': f'sample_size must be between 1 and {MAX_TRANSACTION_SAMPLE_SIZE}'
            }), 400

    result = PopulationTestingService.get_transaction_sample(audit_id, sample_size)
    return jsonify(result)


# ── Document Analysis Endpoints ─────────────────────────────────────────


@fieldwork_bp.route('/analyze/document/<document_id>', methods=['POST'])
@require_auth
def analyze_document(document_id):
    """
    Analyze a document for compliance exceptions.
    Uses OCR/NLP to check for missing elements, tampering, etc.
    """
    _, error = _load_accessible_document(document_id)
    if error:
        return error

    result = DocumentAnalysisService.analyze_document(document_id)
    return jsonify(result)


@fieldwork_bp.route('/analyze/batch/<audit_id>', methods=['POST'])
@require_auth
def batch_analyze_documents(audit_id):
    """Analyze all pending documents for an audit."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    result = DocumentAnalysisService.batch_analyze(audit_id)
    return jsonify(result)


# ── Real-time Fieldwork Assist Endpoints ─────────────────────────────────────────


@fieldwork_bp.route('/assist/<audit_id>', methods=['POST'])
@require_auth
def fieldwork_assist(audit_id):
    """
    Real-time AI assistance during fieldwork.
    
    Request body:
        {
            "question": "Is this transaction authorized?",
            "context": {"document_id": "uuid"} // optional
        }
    """
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    data = request.get_json(silent=True) or {}
    question = data.get('question')
    
    if not question:
        return jsonify({'error': 'question is required'}), 400
    
    context = data.get('context')
    result = FieldworkAssistService.assist(audit_id, question, context)
    return jsonify(result)


@fieldwork_bp.route('/assist/control/<audit_id>/<control_ref>', methods=['GET'])
@require_auth
def check_control_compliance(audit_id, control_ref):
    """Quick check if a control is being met."""
    _, error = _load_accessible_audit(audit_id)
    if error:
        return error

    result = FieldworkAssistService.check_compliance(audit_id, control_ref)
    return jsonify(result)


# ── Evidence Confidence Score Endpoints ─────────────────────────────────────────


@fieldwork_bp.route('/evidence/score/<evidence_id>', methods=['POST'])
@require_auth
def compute_evidence_score(evidence_id):
    """
    Compute confidence score for evidence.
    
    Returns composite score: Integrity + Relevance + Historical Accuracy
    """
    from ..services.confidence_score_service import ConfidenceScoreService
    
    _, error = _load_accessible_evidence(evidence_id)
    if error:
        return error
    
    result = ConfidenceScoreService.compute_full_score(evidence_id)
    return jsonify(result)


@fieldwork_bp.route('/evidence/auto-approve/<evidence_id>', methods=['POST'])
@require_auth
@require_role([UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN])
def auto_approve_evidence(evidence_id):
    """Auto-approve evidence with high confidence score."""
    from ..services.confidence_score_service import THRESHOLD_AUTO_APPROVE
    
    evidence, error = _load_accessible_evidence(evidence_id)
    if error:
        return error
    
    if evidence.confidence_score is None:
        return jsonify({'error': 'No confidence score available'}), 400
    
    if evidence.confidence_score >= THRESHOLD_AUTO_APPROVE:
        evidence.approve(g.current_user.id)
        db.session.commit()
        return jsonify({
            'success': True,
            'action': 'approved',
            'confidenceScore': evidence.confidence_score,
        })
    else:
        return jsonify({
            'success': True,
            'action': 'manual_review_required',
            'confidenceScore': evidence.confidence_score,
            'threshold': THRESHOLD_AUTO_APPROVE,
        })


# ── Fieldwork Progress Endpoints ─────────────────────────────────────────


@fieldwork_bp.route('/progress/<audit_id>', methods=['GET'])
@require_auth
def get_fieldwork_progress(audit_id):
    """Get fieldwork progress for an audit."""
    audit, error = _load_accessible_audit(audit_id)
    if error:
        return error
    
    total_docs = Document.query.filter_by(audit_id=audit_id).count()
    pending_docs = Document.query.filter_by(audit_id=audit_id, status='pending').count()
    approved_docs = Document.query.filter_by(audit_id=audit_id, status='approved').count()
    rejected_docs = Document.query.filter_by(audit_id=audit_id, status='rejected').count()
    
    live_evidence = Evidence.query.filter(
        Evidence.audit_id == audit_id,
        Evidence.deleted_at.is_(None),
    )
    total_evidence = live_evidence.count()
    pending_evidence = live_evidence.filter(Evidence.status == 'pending').count()
    approved_evidence = live_evidence.filter(Evidence.status == 'approved').count()
    flagged_evidence = live_evidence.filter(Evidence.status == 'flagged').count()
    
    return jsonify({
        'success': True,
        'documents': {
            'total': total_docs,
            'pending': pending_docs,
            'approved': approved_docs,
            'rejected': rejected_docs,
        },
        'evidence': {
            'total': total_evidence,
            'pending': pending_evidence,
            'approved': approved_evidence,
            'flagged': flagged_evidence,
        },
        'progress': {
            'documents': round((approved_docs / total_docs * 100) if total_docs > 0 else 0),
            'evidence': round((approved_evidence / total_evidence * 100) if total_evidence > 0 else 0),
        },
    })


# ── Fieldwork Summary Endpoints ───────────────────────────���─��───────────


@fieldwork_bp.route('/summary/<audit_id>', methods=['GET'])
@require_auth
def get_fieldwork_summary(audit_id):
    """Get a comprehensive fieldwork summary."""
    from ..models import Finding
    
    audit, error = _load_accessible_audit(audit_id)
    if error:
        return error
    
    findings_critical = Finding.query.filter_by(
        audit_id=audit_id, severity='critical', status='open'
    ).count()
    findings_high = Finding.query.filter_by(
        audit_id=audit_id, severity='high', status='open'
    ).count()
    findings_medium = Finding.query.filter_by(
        audit_id=audit_id, severity='medium', status='open'
    ).count()
    findings_low = Finding.query.filter_by(
        audit_id=audit_id, severity='low', status='open'
    ).count()
    
    return jsonify({
        'success': True,
        'auditId': audit_id,
        'auditCode': audit.audit_code,
        'riskLevel': audit.risk_level,
        'findings': {
            'critical': findings_critical,
            'high': findings_high,
            'medium': findings_medium,
            'low': findings_low,
            'total': findings_critical + findings_high + findings_medium + findings_low,
        },
        'status': audit.status,
        'progress': audit.progress,
    })
