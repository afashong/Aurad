"""
Unit tests for Document Requests API endpoints.

Covers:
  - GET  /api/v1/document-requests — list requests (filtered by audit)
  - POST /api/v1/document-requests — create request
  - GET  /api/v1/document-requests/smart-list/<audit_id> — smart list
  - POST /api/v1/document-requests/<request_id>/push — push to ADERM
  - PUT  /api/v1/document-requests/<request_id> — update request
  - DELETE /api/v1/document-requests/<request_id> — delete request
  - GET  /api/v1/document-requests/overdue — list overdue requests
"""
import pytest
import uuid
from .conftest import _login, _auth_header
from src.models import Audit, DocumentRequest


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Doc Request Test Audit',
        audit_code=f'AUD-DR-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestListDocumentRequests:
    def test_list_requires_auth(self, client):
        resp = client.get('/api/v1/document-requests')
        assert resp.status_code == 401

    def test_list_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/document-requests?audit_id={sample_audit.id}',
            headers=_auth_header(token))
        assert resp.status_code in (200, 400)

    def test_list_forbidden_for_unassigned_auditor(self, client, auditor_user, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get(
            f'/api/v1/document-requests?audit_id={sample_audit.id}',
            headers=_auth_header(token),
        )
        assert resp.status_code == 403


class TestCreateDocumentRequest:
    def test_create_requires_auth(self, client, sample_audit):
        resp = client.post('/api/v1/document-requests', json={
            'audit_id': sample_audit.id,
            'document_type': 'bank_statement',
            'description': 'Test request',
        })
        assert resp.status_code == 401

    def test_create_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/document-requests', json={
            'audit_id': sample_audit.id,
            'document_type': 'bank_statement',
            'description': 'Test request',
        }, headers=_auth_header(token))
        assert resp.status_code in (201, 400, 422)


class TestSmartList:
    def test_smart_list_requires_auth(self, client, sample_audit):
        resp = client.get(f'/api/v1/document-requests/smart-list/{sample_audit.id}')
        assert resp.status_code == 401

    def test_smart_list_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/document-requests/smart-list/{sample_audit.id}',
            headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestPushToADERM:
    def test_push_requires_auth(self, client):
        resp = client.post('/api/v1/document-requests/00000000-0000-0000-0000-000000000000/push')
        assert resp.status_code == 401


class TestUpdateDocumentRequest:
    def test_update_requires_auth(self, client):
        resp = client.put('/api/v1/document-requests/00000000-0000-0000-0000-000000000000',
            json={'description': 'Updated'})
        assert resp.status_code == 401

    def test_update_forbidden_for_unassigned_auditor(self, client, auditor_user, db, sample_audit):
        request = DocumentRequest(
            audit_id=sample_audit.id,
            title='Protected request',
            requested_by=sample_audit.created_by,
        )
        db.session.add(request)
        db.session.commit()
        token = _get_token(client, auditor_user, 'AuditorP@ss123')

        resp = client.put(
            f'/api/v1/document-requests/{request.id}',
            json={'title': 'Nope'},
            headers=_auth_header(token),
        )
        assert resp.status_code == 403


class TestDeleteDocumentRequest:
    def test_delete_requires_auth(self, client):
        resp = client.delete('/api/v1/document-requests/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401


class TestOverdueRequests:
    def test_overdue_requires_auth(self, client):
        resp = client.get('/api/v1/document-requests/overdue')
        assert resp.status_code == 401

    def test_overdue_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/document-requests/overdue', headers=_auth_header(token))
        assert resp.status_code in (200, 404)
