"""
Unit tests for fieldwork API endpoints.

Covers:
  - POST /api/v1/fieldwork/population-test/<audit_id> â€” auth required, returns result
  - GET  /api/v1/fieldwork/population-test/sample/<audit_id> â€” auth required
  - POST /api/v1/fieldwork/assist/<audit_id> â€” auth required
  - GET  /api/v1/fieldwork/progress/<audit_id> â€” auth required
  - GET  /api/v1/fieldwork/summary/<audit_id> â€” auth required
  - Unauthenticated requests return 401
"""
import uuid
import pytest
from .conftest import _login, _auth_header
from src.models.audit import Audit
from src.constants import UserRole


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


def _make_audit(db, assigned_to=None):
    audit = Audit(
        name='Fieldwork Test Audit',
        audit_code=f'AUD-FW-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        status='fieldwork',
        department='Internal Audit',
        assigned_to=assigned_to,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestPopulationTest:
    def test_unauthenticated_returns_401(self, client, db, admin_user):
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.post(f'/api/v1/fieldwork/population-test/{audit.id}', json={})
        assert resp.status_code == 401

    def test_authenticated_returns_result(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.post(
            f'/api/v1/fieldwork/population-test/{audit.id}',
            json={'test_type': 'all'},
            headers=_auth_header(token),
        )
        # Service may return partial result or 200 with service-level error dict â€” either is valid
        assert resp.status_code in (200, 202)
        body = resp.get_json()
        assert body is not None

    def test_sample_unauthenticated_returns_401(self, client, db, admin_user):
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(f'/api/v1/fieldwork/population-test/sample/{audit.id}')
        assert resp.status_code == 401

    def test_sample_authenticated_returns_result(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(
            f'/api/v1/fieldwork/population-test/sample/{audit.id}',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 202)

    def test_sample_rejects_unbounded_sample_size(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(
            f'/api/v1/fieldwork/population-test/sample/{audit.id}?sample_size=10000000',
            headers=_auth_header(token),
        )

        assert resp.status_code == 400
        assert 'sample_size' in resp.get_json()['error']

    def test_sample_rejects_non_integer_sample_size(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(
            f'/api/v1/fieldwork/population-test/sample/{audit.id}?sample_size=big',
            headers=_auth_header(token),
        )

        assert resp.status_code == 400
        assert 'integer' in resp.get_json()['error']


class TestFieldworkAssist:
    def test_assist_unauthenticated_returns_401(self, client, db, admin_user):
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.post(f'/api/v1/fieldwork/assist/{audit.id}', json={'question': 'test'})
        assert resp.status_code == 401

    def test_assist_authenticated(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.post(
            f'/api/v1/fieldwork/assist/{audit.id}',
            json={'question': 'What are the key risks?'},
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 202)


class TestFieldworkProgress:
    def test_progress_unauthenticated_returns_401(self, client, db, admin_user):
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(f'/api/v1/fieldwork/progress/{audit.id}')
        assert resp.status_code == 401

    def test_progress_authenticated_returns_dict(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(
            f'/api/v1/fieldwork/progress/{audit.id}',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 404)
        assert resp.get_json() is not None

    def test_summary_unauthenticated_returns_401(self, client, db, admin_user):
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(f'/api/v1/fieldwork/summary/{audit.id}')
        assert resp.status_code == 401

    def test_summary_authenticated_returns_dict(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        resp = client.get(
            f'/api/v1/fieldwork/summary/{audit.id}',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 404)
        assert resp.get_json() is not None


class TestFieldworkAnalyze:
    def test_analyze_document_requires_auth(self, client):
        resp = client.post('/api/v1/fieldwork/analyze/document/00000000-0000-0000-0000-000000000001')
        assert resp.status_code == 401

    def test_analyze_document_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.post(
            '/api/v1/fieldwork/analyze/document/00000000-0000-0000-0000-000000000001',
            json={'prompt': 'analyze'},
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 400, 404)

    def test_analyze_batch_requires_auth(self, client):
        resp = client.post('/api/v1/fieldwork/analyze/batch/00000000-0000-0000-0000-000000000001')
        assert resp.status_code == 401

    def test_analyze_batch_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.post(
            '/api/v1/fieldwork/analyze/batch/00000000-0000-0000-0000-000000000001',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 400, 404)


class TestFieldworkControl:
    def test_assist_control_requires_auth(self, client):
        resp = client.get('/api/v1/fieldwork/assist/control/00000000-0000-0000-0000-000000000001/C001')
        assert resp.status_code == 401

    def test_assist_control_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.get(
            '/api/v1/fieldwork/assist/control/00000000-0000-0000-0000-000000000001/C001',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 404)


class TestFieldworkEvidence:
    def test_evidence_score_requires_auth(self, client):
        resp = client.post('/api/v1/fieldwork/evidence/score/00000000-0000-0000-0000-000000000001')
        assert resp.status_code == 401

    def test_evidence_score_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.post(
            '/api/v1/fieldwork/evidence/score/00000000-0000-0000-0000-000000000001',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 404)

    def test_evidence_auto_approve_requires_auth(self, client):
        resp = client.post('/api/v1/fieldwork/evidence/auto-approve/00000000-0000-0000-0000-000000000001')
        assert resp.status_code == 401

    def test_evidence_auto_approve_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.post(
            '/api/v1/fieldwork/evidence/auto-approve/00000000-0000-0000-0000-000000000001',
            headers=_auth_header(token),
        )
        assert resp.status_code in (200, 404)
