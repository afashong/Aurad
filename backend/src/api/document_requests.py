"""
Document Request API endpoints
Handles smart document request lists and pushing to ADERM
"""
import logging
from flask import Blueprint, request, jsonify, g, current_app
from datetime import datetime
from ..models import db, Document, DocumentRequest, Audit
from ..middleware.auth import require_auth
from ..constants import UserRole
from .access import audit_access_denied, can_access_audit
from ._helpers import api_error

logger = logging.getLogger(__name__)

doc_requests_bp = Blueprint('document_requests', __name__)


def _role_value(user) -> str:
    role = getattr(user, 'role', '')
    return role.value if hasattr(role, 'value') else str(role)


@doc_requests_bp.route('', methods=['GET'])
@require_auth
def list_document_requests():
    """
    List document requests for an audit.
    
    Query params:
        audit_id     — filter by audit
        status      — pending | sent | received | rejected
        category   — filter by document category
    """
    audit_id = request.args.get('audit_id')
    status = request.args.get('status')
    category = request.args.get('category')
    
    query = DocumentRequest.query
    
    if audit_id:
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return jsonify({'error': 'Audit not found'}), 404
        if not can_access_audit(g.current_user, audit):
            return audit_access_denied()
        query = query.filter(DocumentRequest.audit_id == audit_id)
    else:
        query = query.join(Audit)
        role = _role_value(g.current_user)
        if role == UserRole.SUPER_ADMIN.value:
            pass
        elif role == UserRole.AUDIT_HEAD.value:
            query = query.filter(Audit.department == g.current_user.department)
        else:
            query = query.filter(
                (Audit.assigned_to == g.current_user.id) |
                (Audit.created_by == g.current_user.id)
            )
    if status:
        query = query.filter(DocumentRequest.status == status)
    if category:
        query = query.filter(DocumentRequest.category == category)
    
    requests = query.order_by(DocumentRequest.due_date.asc()).all()
    
    return jsonify({
        'requests': [r.to_dict() for r in requests]
    })


@doc_requests_bp.route('', methods=['POST'])
@require_auth
def create_document_request():
    """
    Create a new document request.
    
    Request body:
        {
            "audit_id": "uuid",
            "title": "Q1 Access Control Review",
            "description": "Review of user access rights...",
            "category": "access_control",
            "due_date": "2026-04-15T00:00:00Z",
            "push_to_aderm": false
        }
    """
    data = request.get_json()
    
    audit_id = data.get('audit_id')
    title = data.get('title')
    
    if not audit_id or not title:
        return jsonify({'error': 'audit_id and title are required'}), 400
    
    audit = Audit.query.get(audit_id)
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()
    
    due_date = None
    if data.get('due_date'):
        due_date = datetime.fromisoformat(data['due_date'].replace('Z', '+00:00'))
    
    doc_request = DocumentRequest(
        audit_id=audit_id,
        title=title,
        description=data.get('description'),
        category=data.get('category'),
        due_date=due_date,
        requested_by=g.current_user.id,
    )
    
    db.session.add(doc_request)
    db.session.commit()
    
    pushed = False
    if data.get('push_to_aderm', False):
        push_result = _push_to_aderm(doc_request)
        pushed = push_result.get('success', False)
    
    return jsonify({
        'request': doc_request.to_dict(),
        'pushedToAdderm': pushed
    }), 201


@doc_requests_bp.route('/smart-list/<audit_id>', methods=['GET'])
@require_auth
def generate_smart_list(audit_id):
    """
    Generate smart document request list by scanning existing documents
    and highlighting missing/outdated documents.
    """
    audit = Audit.query.get(audit_id)
    if not audit:
        return jsonify({'error': 'Audit not found'}), 404
    if not can_access_audit(g.current_user, audit):
        return audit_access_denied()
    
    existing_docs = Document.query.filter_by(audit_id=audit_id).all()
    existing_by_type = {}
    for doc in existing_docs:
        if doc.document_type:
            if doc.document_type not in existing_by_type:
                existing_by_type[doc.document_type] = []
            existing_by_type[doc.document_type].append({
                'id': doc.id,
                'filename': doc.filename,
                'created_at': doc.created_at.isoformat() if doc.created_at else None,
            })
    
    recommended = []
    
    recommended.append({
        'category': 'policies',
        'title': 'Current IT Security Policy',
        'description': 'Latest IT security policy and procedures',
        'priority': 'high',
    })
    recommended.append({
        'category': 'access_control',
        'title': 'User Access Rights Report',
        'description': 'Current user access rights as of audit date',
        'priority': 'high',
    })
    recommended.append({
        'category': 'logs',
        'title': 'Security Incident Logs',
        'description': 'Security event logs for audit period',
        'priority': 'medium',
    })
    recommended.append({
        'category': 'network',
        'title': 'Network Diagram',
        'description': 'Current network architecture diagram',
        'priority': 'medium',
    })
    recommended.append({
        'category': 'change_management',
        'title': 'Change Management Log',
        'description': 'IT changes made during audit period',
        'priority': 'medium',
    })
    
    return jsonify({
        'auditId': audit_id,
        'existingDocuments': existing_by_type,
        'recommendedRequests': recommended,
        'smartRecommendations': recommended,
    })


@doc_requests_bp.route('/<request_id>/push', methods=['POST'])
@require_auth
def push_request_to_aderm(request_id):
    """Push a document request to ADERM."""
    doc_request = DocumentRequest.query.get(request_id)
    if not doc_request:
        return jsonify({'error': 'Document request not found'}), 404
    if not can_access_audit(g.current_user, doc_request.audit):
        return audit_access_denied()
    
    result = _push_to_aderm(doc_request)
    return jsonify(result)


@doc_requests_bp.route('/<request_id>', methods=['PUT'])
@require_auth
def update_document_request(request_id):
    """Update a document request."""
    doc_request = DocumentRequest.query.get(request_id)
    if not doc_request:
        return jsonify({'error': 'Document request not found'}), 404
    if not can_access_audit(g.current_user, doc_request.audit):
        return audit_access_denied()
    
    data = request.get_json()
    
    if 'title' in data:
        doc_request.title = data['title']
    if 'description' in data:
        doc_request.description = data['description']
    if 'category' in data:
        doc_request.category = data['category']
    if 'due_date' in data:
        doc_request.due_date = datetime.fromisoformat(data['due_date'].replace('Z', '+00:00'))
    if 'status' in data:
        doc_request.status = data['status']
    
    doc_request.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'request': doc_request.to_dict()})


@doc_requests_bp.route('/<request_id>', methods=['DELETE'])
@require_auth
def delete_document_request(request_id):
    """Delete (cancel) a document request."""
    doc_request = DocumentRequest.query.get(request_id)
    if not doc_request:
        return jsonify({'error': 'Document request not found'}), 404
    if not can_access_audit(g.current_user, doc_request.audit):
        return audit_access_denied()
    
    doc_request.status = 'cancelled'
    doc_request.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'message': 'Document request cancelled'})


@doc_requests_bp.route('/overdue', methods=['GET'])
@require_auth
def list_overdue_requests():
    """List overdue document requests."""
    now = datetime.utcnow()
    
    query = DocumentRequest.query.join(Audit)
    role = _role_value(g.current_user)
    if role == UserRole.AUDIT_HEAD.value:
        query = query.filter(Audit.department == g.current_user.department)
    elif role == UserRole.AUDITOR.value:
        query = query.filter(
            (Audit.assigned_to == g.current_user.id) |
            (Audit.created_by == g.current_user.id)
        )

    overdue = query.filter(
        DocumentRequest.due_date < now,
        DocumentRequest.status.in_(['pending', 'sent']),
    ).all()
    
    return jsonify({
        'overdue': [r.to_dict() for r in overdue],
        'count': len(overdue),
    })


def _push_to_aderm(doc_request):
    """
    Push a document request to ADERM.
    
    This would call the ADERM API to create a formal document request.
    """
    aderm_url = current_app.config.get('ADERM_URL', 'http://localhost:8001')
    
    payload = {
        'auditCode': doc_request.audit.audit_code if doc_request.audit else 'UNKNOWN',
        'title': doc_request.title,
        'description': doc_request.description,
        'category': doc_request.category,
        'dueDate': doc_request.due_date.isoformat() if doc_request.due_date else None,
        'requestedBy': doc_request.requested_by,
        'source': 'AURA',
        'timestamp': datetime.utcnow().isoformat(),
    }
    
    try:
        import requests
        from ..services.integration_auth import service_headers
        response = requests.post(
            f"{aderm_url}/api/document-requests",
            json=payload,
            timeout=15,
            headers=service_headers()
        )
        
        if response.status_code in (200, 201):
            aderm_response = response.json()
            doc_request.aderm_request_id = aderm_response.get('requestId')
            doc_request.status = 'sent'
            doc_request.updated_at = datetime.utcnow()
            db.session.commit()
            
            return {
                'success': True,
                'message': 'Document request pushed to ADERM',
                'adermRequestId': doc_request.aderm_request_id,
            }
        else:
            return {
                'success': False,
                'error': f'ADERM returned status {response.status_code}',
            }
            
    except Exception as e:
        api_error(e, 'Failed to push document request to ADERM')
        return {
            'success': False,
            'error': 'Failed to push document request to ADERM',
        }
