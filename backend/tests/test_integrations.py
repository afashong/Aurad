"""
Unit tests for Integration API endpoints.

Covers:
  - POST /api/v1/integrations/aderm/sso — generate SSO token for ADERM
  - POST /api/v1/integrations/prerat/sso — generate SSO token for PreRat
  - POST /api/v1/integrations/arat/sso — generate SSO token for ARat
  - POST /api/v1/integrations/forma/sso — generate SSO token for Forma
  - POST /api/v1/integrations/verify-sso — verify incoming SSO token
  - POST /api/v1/integrations/prerat/checklist/<audit_id> — push checklist to PreRat
  - POST /api/v1/integrations/prerat/checklist/generate — generate checklist
  - GET  /api/v1/integrations/aderm/reconciliation/dead-letter — list dead-letter webhooks
  - POST /api/v1/integrations/aderm/reconciliation/dead-letter/<log_id>/reprocess — reprocess
  - DELETE /api/v1/integrations/aderm/reconciliation/dead-letter/<log_id> — discard
"""
import uuid
import hashlib
import hmac
import json
import time
import pytest
from .conftest import _login, _auth_header
from src.models import Audit


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Integration Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestSSOTokens:
    def test_aderm_sso_requires_auth(self, client, sample_audit):
        resp = client.post('/api/v1/integrations/aderm/sso', json={
            'target_url': 'http://aderm.internal',
        })
        assert resp.status_code == 401

    def test_aderm_sso_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/integrations/aderm/sso', json={
            'target_url': 'http://aderm.internal',
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404, 502)

    def test_prerat_sso_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/integrations/prerat/sso', json={
            'target_url': 'http://prerat.internal',
            'assessment_type': 'risk',
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404, 502)

    def test_arat_sso_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/integrations/arat/sso', json={
            'target_url': 'http://arat.internal',
            'risk_category': 'operational',
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404, 502)

    def test_forma_sso_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/integrations/forma/sso', json={
            'target_url': 'http://forma.internal',
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404, 502)


class TestVerifySSO:
    def test_verify_sso_requires_integration_secret(self, client):
        resp = client.post('/api/v1/integrations/verify-sso', json={
            'token': 'some.jwt.token',
        })
        # Missing X-Integration-Secret header
        assert resp.status_code == 401


class TestPreRatChecklist:
    def test_push_checklist_requires_auth(self, client, sample_audit):
        resp = client.post(f'/api/v1/integrations/prerat/checklist/{sample_audit.id}')
        assert resp.status_code == 401

    def test_push_checklist_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/integrations/prerat/checklist/{sample_audit.id}',
            headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404, 502)

    def test_generate_checklist_requires_auth(self, client):
        resp = client.post('/api/v1/integrations/prerat/checklist/generate', json={
            'audit_id': 1,
        })
        assert resp.status_code == 401


class TestARatSync:
    def test_sync_forbidden_for_unassigned_auditor(self, client, auditor_user, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')

        resp = client.post(
            f'/api/v1/integrations/arat/sync/{sample_audit.id}',
            headers=_auth_header(token),
        )

        assert resp.status_code == 403

    def test_risk_assessment_forbidden_for_unassigned_auditor(self, client, auditor_user, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')

        resp = client.get(
            f'/api/v1/integrations/arat/risk-assessment/{sample_audit.id}',
            headers=_auth_header(token),
        )

        assert resp.status_code == 403


class TestADERMDeadLetter:
    def test_list_dead_letter_requires_admin(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get('/api/v1/integrations/system/aderm/reconciliation/dead-letter',
            headers=_auth_header(token))
        # Auditor shouldn't have access
        assert resp.status_code in (403, 404)

    def test_list_dead_letter_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/integrations/system/aderm/reconciliation/dead-letter',
            headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestIntegrationEndpoints:
    def test_integration_status_requires_auth(self, client):
        resp = client.get('/api/v1/integrations/status')
        assert resp.status_code == 401

    def test_integration_status_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/integrations/status', headers=_auth_header(token))
        assert resp.status_code in (200, 404)


def _signed_forma_headers(body: bytes, secret: str = 'change-me-in-production') -> dict:
    ts = str(int(time.time()))
    sig = hmac.new(secret.encode(), f'{ts}.'.encode() + body, hashlib.sha256).hexdigest()
    return {
        'Content-Type': 'application/json',
        'X-Forma-Timestamp': ts,
        'X-Forma-Signature': f'sha256={sig}',
    }


class TestFormaReportGeneratedWebhook:
    def test_requires_forma_hmac_signature(self, client, sample_audit):
        resp = client.post('/api/v1/integrations/webhooks/forma/report-generated', json={
            'auditId': sample_audit.id,
            'reportId': 'forma-report-1',
            'templateId': 'ecap-001',
            'status': 'completed',
        })

        assert resp.status_code == 401

    def test_accepts_valid_forma_hmac_payload(self, client, sample_audit):
        client.application.config['FORMA_URL'] = 'https://forma.example.com'
        payload = {
            'auditId': sample_audit.id,
            'reportId': 'forma-report-1',
            'templateId': 'ecap-001',
            'status': 'completed',
            'downloadUrl': 'https://forma.example.com/download/forma-report-1',
        }
        body = json.dumps(payload, separators=(',', ':')).encode()

        resp = client.post(
            '/api/v1/integrations/webhooks/forma/report-generated',
            data=body,
            headers=_signed_forma_headers(body),
        )

        assert resp.status_code == 200
        assert resp.get_json()['status'] == 'processed'

    def test_rejects_unknown_forma_status(self, client, sample_audit):
        payload = {
            'auditId': sample_audit.id,
            'reportId': 'forma-report-1',
            'templateId': 'ecap-001',
            'status': 'surprise',
        }
        body = json.dumps(payload, separators=(',', ':')).encode()

        resp = client.post(
            '/api/v1/integrations/webhooks/forma/report-generated',
            data=body,
            headers=_signed_forma_headers(body),
        )

        assert resp.status_code == 400
        assert resp.get_json()['error'] == 'Invalid webhook payload'

    def test_rejects_forma_download_url_on_wrong_origin(self, client, sample_audit):
        client.application.config['FORMA_URL'] = 'https://forma.example.com'
        payload = {
            'auditId': sample_audit.id,
            'reportId': 'forma-report-1',
            'templateId': 'ecap-001',
            'status': 'completed',
            'downloadUrl': 'https://evil.example.net/download/forma-report-1',
        }
        body = json.dumps(payload, separators=(',', ':')).encode()

        resp = client.post(
            '/api/v1/integrations/webhooks/forma/report-generated',
            data=body,
            headers=_signed_forma_headers(body),
        )

        assert resp.status_code == 400
        assert resp.get_json()['error'] == 'downloadUrl must use the configured Forma origin'
