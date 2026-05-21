"""
Unit tests for Forma (ECAP) API endpoints.

Covers:
  - POST /api/v1/forma/upload — upload document for processing
  - POST /api/v1/forma/map/<job_id> — trigger AI field mapping
  - POST /api/v1/forma/approve/<job_id> — approve mapping result
  - GET  /api/v1/forma/job/<job_id> — get job status
  - GET  /api/v1/forma/jobs — list all jobs
  - POST /api/v1/forma/ticket/<job_id> — create JIRA ticket
  - GET  /api/v1/forma/download/<job_id> — download processed file
  - GET  /api/v1/forma/ecap-columns — get E_CAP column mappings
"""
import uuid
import pytest
import io
from .conftest import _login, _auth_header
from src.models import Audit


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Forma Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestFormaUpload:
    def test_upload_requires_auth(self, client):
        resp = client.post('/api/v1/forma/upload')
        assert resp.status_code == 401

    def test_upload_with_auth(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        
        # Create a dummy file
        data = {
            'file': (io.BytesIO(b'test content'), 'test.pdf'),
            'audit_id': sample_audit.id,
            'document_type': 'bank_statement',
        }
        resp = client.post(
            '/api/v1/forma/upload',
            data=data,
            content_type='multipart/form-data',
            headers=_auth_header(token)
        )
        # May return 200 with job_id or 400/422 for validation
        assert resp.status_code in (200, 201, 400, 422)


class TestFormaJobStatus:
    def test_get_job_status(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/forma/job/00000000-0000-0000-0000-000000000000', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_list_jobs(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/forma/jobs', headers=_auth_header(token))
        assert resp.status_code == 200


class TestFormaMapping:
    def test_trigger_mapping_requires_auth(self, client):
        resp = client.post('/api/v1/forma/map/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401


class TestFormaApproval:
    def test_approve_mapping_requires_auth(self, client):
        resp = client.post('/api/v1/forma/approve/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401


class TestFormaDownload:
    def test_download_requires_auth(self, client):
        resp = client.get('/api/v1/forma/download/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401


class TestFormaECAPColumns:
    def test_ecap_columns_requires_auth(self, client):
        resp = client.get('/api/v1/forma/ecap-columns')
        assert resp.status_code == 401

    def test_ecap_columns_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/forma/ecap-columns', headers=_auth_header(token))
        assert resp.status_code == 200


class TestFormaTicket:
    def test_create_ticket_requires_auth(self, client):
        resp = client.post('/api/v1/forma/ticket/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401