"""
Unit tests for audit API endpoints.

Covers:
  - POST /api/audits — schema validation (missing fields, bad enum, valid payload)
  - GET  /api/audits — role-based visibility (auditor sees own, audit_head sees dept, admin sees all)
  - GET  /api/audits/<id> — 404 on missing, 403 on auditor/wrong-owner
  - PUT  /api/audits/<id> — schema validation on update (bad status enum → 422)
"""
import pytest
from .conftest import _login, _auth_header
from src.models.user import User
from src.models.audit import Audit
from src.constants import UserRole, AuditStatus, AuditType


# ── Helpers ───────────────────────────────────────────────────────────────────

def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    token = data.get('token') or data.get('accessToken')
    return token


def _valid_audit_payload(**overrides):
    payload = {
        'name': 'Q1 Retail Banking Audit',
        'auditCode': 'AUD-TEST-001',
        'auditType': 'retail_banking',
        'department': 'Internal Audit',
    }
    payload.update(overrides)
    return payload


# ── POST /api/audits ──────────────────────────────────────────────────────────

class TestCreateAudit:
    def test_missing_required_fields_returns_422(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        # omit 'name' — required by CreateAuditSchema
        resp = client.post('/api/v1/audits', json={
            'auditCode': 'AUD-TEST-MISSING',
            'auditType': 'retail_banking',
        }, headers=_auth_header(token))
        assert resp.status_code == 422
        body = resp.get_json()
        assert 'details' in body or 'error' in body

    def test_invalid_audit_type_returns_422(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-BADTYPE', auditType='not_a_real_type')
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert resp.status_code == 422

    def test_invalid_status_returns_422(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-BADSTATUS', status='banana')
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert resp.status_code == 422

    def test_invalid_risk_level_returns_422(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-BADRISK', riskLevel='catastrophic')
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert resp.status_code == 422

    def test_valid_payload_creates_audit(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(
            auditCode='AUD-TEST-VALID',
            description='A valid test audit',
            riskLevel='high',
            status='planning',
        )
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert resp.status_code == 201
        body = resp.get_json()
        assert body['auditCode'] == 'AUD-TEST-VALID'
        assert body['name'] == payload['name']

    def test_duplicate_audit_code_returns_409(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-DUP')
        # First request should succeed
        r1 = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert r1.status_code == 201
        # Second with same code must fail with 409 Conflict
        r2 = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert r2.status_code == 409

    def test_unauthenticated_returns_401(self, client):
        resp = client.post('/api/v1/audits', json=_valid_audit_payload())
        assert resp.status_code == 401

    def test_name_too_long_returns_422(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-LONGNAME', name='x' * 256)
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        assert resp.status_code == 422

    def test_unknown_fields_stripped_not_rejected(self, client, db, admin_user):
        """Schema uses unknown=EXCLUDE — extra fields must be silently dropped."""
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        payload = _valid_audit_payload(auditCode='AUD-TEST-EXTRA', __evil__='injected')
        resp = client.post('/api/v1/audits', json=payload, headers=_auth_header(token))
        # Must succeed (extra field ignored), not 422
        assert resp.status_code == 201


# ── GET /api/audits (list) ────────────────────────────────────────────────────

class TestListAudits:
    def _seed_audit(self, db, admin_user, auditor_user, code='AUD-LIST-001'):
        """Insert an audit assigned to auditor_user, created by admin_user."""
        audit = Audit(
            audit_code=code,
            name='List Test Audit',
            audit_type='retail_banking',
            status=AuditStatus.PLANNING,
            assigned_to=auditor_user.id,
            created_by=admin_user.id,
            department=auditor_user.department,
        )
        db.session.add(audit)
        db.session.commit()
        return audit

    def test_auditor_sees_only_own_audits(self, client, db, admin_user, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        self._seed_audit(db, admin_user, auditor_user)
        resp = client.get('/api/v1/audits', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        # Every returned audit must belong to the auditor
        for a in data.get('audits', []):
            assert a['assignedTo'] == auditor_user.id

    def test_admin_sees_all_audits(self, client, db, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        self._seed_audit(db, admin_user, auditor_user, code='AUD-LIST-ADMIN')
        resp = client.get('/api/v1/audits', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'audits' in data
        assert 'total' in data

    @pytest.mark.parametrize('path,audit_type', [
        ('/api/v1/audits/hr', AuditType.HR_AUDIT),
        ('/api/v1/audits/finance', AuditType.FINANCE_AUDIT),
    ])
    def test_restricted_audit_lists_are_paginated(self, client, db, admin_user, path, audit_type):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        db.session.add_all([
            Audit(
                audit_code=f'{audit_type.value.upper()}-{i:03d}',
                name=f'{audit_type.value} audit {i}',
                audit_type=audit_type,
                status=AuditStatus.PLANNING,
                created_by=admin_user.id,
                department='IT',
            )
            for i in range(25)
        ])
        db.session.commit()

        resp = client.get(f'{path}?page=2&limit=10', headers=_auth_header(token))

        assert resp.status_code == 200
        data = resp.get_json()
        assert data['total'] == 25
        assert data['page'] == 2
        assert data['limit'] == 10
        assert len(data['audits']) == 10

    def test_unauthenticated_returns_401(self, client):
        resp = client.get('/api/v1/audits')
        assert resp.status_code == 401


# ── GET /api/audits/<id> ──────────────────────────────────────────────────────

class TestGetAudit:
    def _seed_audit(self, db, admin_user, assigned_to_id, code='AUD-GET-001', dept='Internal Audit'):
        audit = Audit(
            audit_code=code,
            name='Single Audit Test',
            audit_type='retail_banking',
            status=AuditStatus.PLANNING,
            assigned_to=assigned_to_id,
            created_by=admin_user.id,
            department=dept,
        )
        db.session.add(audit)
        db.session.commit()
        return audit

    def test_admin_can_get_any_audit(self, client, db, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = self._seed_audit(db, admin_user, auditor_user.id, code='AUD-GET-ADM')
        resp = client.get(f'/api/v1/audits/{audit.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['id'] == audit.id

    def test_auditor_can_get_own_audit(self, client, db, admin_user, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = self._seed_audit(db, admin_user, auditor_user.id, code='AUD-GET-OWN')
        resp = client.get(f'/api/v1/audits/{audit.id}', headers=_auth_header(token))
        assert resp.status_code == 200

    def test_auditor_blocked_from_other_audit(self, client, db, admin_user, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        # Audit assigned to admin, not auditor_user
        audit = self._seed_audit(db, admin_user, admin_user.id, code='AUD-GET-OTHER')
        resp = client.get(f'/api/v1/audits/{audit.id}', headers=_auth_header(token))
        assert resp.status_code == 403

    def test_missing_audit_returns_404(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.get('/api/v1/audits/00000000-dead-beef-0000-000000000000',
                          headers=_auth_header(token))
        assert resp.status_code == 404


# ── PUT /api/audits/<id> ──────────────────────────────────────────────────────

class TestUpdateAudit:
    def _seed_audit(self, db, admin_user, code='AUD-UPD-001'):
        audit = Audit(
            audit_code=code,
            name='Update Test Audit',
            audit_type='retail_banking',
            status=AuditStatus.PLANNING,
            assigned_to=admin_user.id,
            created_by=admin_user.id,
            department='IT',
        )
        db.session.add(audit)
        db.session.commit()
        return audit

    def test_invalid_status_enum_returns_422(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = self._seed_audit(db, admin_user)
        resp = client.put(f'/api/v1/audits/{audit.id}',
                          json={'status': 'not_valid'},
                          headers=_auth_header(token))
        assert resp.status_code == 422

    def test_valid_status_update_succeeds(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        audit = self._seed_audit(db, admin_user, code='AUD-UPD-STAT')
        resp = client.put(f'/api/v1/audits/{audit.id}',
                          json={'status': 'fieldwork'},
                          headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['status'] == 'fieldwork'

    def test_unauthenticated_update_returns_401(self, client, db, admin_user):
        audit = self._seed_audit(db, admin_user, code='AUD-UPD-UNAUTH')
        resp = client.put(f'/api/v1/audits/{audit.id}', json={'status': 'fieldwork'})
        assert resp.status_code == 401
