"""
Unit tests for findings API endpoints.

Covers:
  - POST /api/findings — create finding (valid, missing fields, bad severity, wrong audit)
  - GET  /api/findings — list with filters (audit_id, severity, status)
  - GET  /api/findings/<id> — 404 on missing, 403 on wrong owner
  - PUT  /api/findings/<id> — update title, severity, status; invalid enum → 400
  - POST /api/findings/<id>/resolve — transitions open → resolved
  - POST /api/findings/<id>/close  — audit_head only; auditor gets 403
  - DELETE /api/findings/<id>      — super_admin only; auditor gets 403
  - RBAC: auditor cannot read findings from audit they are not assigned to
"""
import uuid
import pytest
from .conftest import _login, _auth_header
from src.models.audit import Audit
from src.models.finding import Finding
from src.constants import UserRole, AuditStatus, FindingSeverity, FindingStatus


# ── Helpers ────────────────────────────────────────────────────────────────────

def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


def _make_audit(db, assigned_to=None, department='Internal Audit'):
    audit = Audit(
        name='Controls Review',
        audit_code=f'AUD-FIND-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        status=AuditStatus.FIELDWORK if hasattr(AuditStatus, 'FIELDWORK') else 'fieldwork',
        department=department,
        assigned_to=assigned_to,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


def _valid_finding_payload(audit_id, **overrides):
    payload = {
        'auditId': audit_id,
        'title': 'Segregation of duties gap',
        'severity': 'high',
        'description': 'AP process allows single user to both create and approve invoices.',
        'category': 'Access Control',
    }
    payload.update(overrides)
    return payload


# ── POST /api/findings ─────────────────────────────────────────────────────────

class TestCreateFinding:
    def test_admin_creates_finding_returns_201(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        resp = client.post('/api/v1/findings',
                           json=_valid_finding_payload(audit.id),
                           headers=_auth_header(token))
        assert resp.status_code == 201
        body = resp.get_json()
        assert body['title'] == 'Segregation of duties gap'
        assert body['severity'] == 'high'
        assert body['status'] == FindingStatus.OPEN.value

    def test_missing_required_fields_returns_422(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        # omit 'title' (required)
        resp = client.post('/api/v1/findings',
                           json={'auditId': audit.id, 'severity': 'low'},
                           headers=_auth_header(token))
        assert resp.status_code == 422

    def test_invalid_severity_returns_422(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        resp = client.post('/api/v1/findings',
                           json=_valid_finding_payload(audit.id, severity='catastrophic'),
                           headers=_auth_header(token))
        assert resp.status_code == 422

    def test_nonexistent_audit_returns_404(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        resp = client.post('/api/v1/findings',
                           json=_valid_finding_payload('00000000-0000-0000-0000-000000000000'),
                           headers=_auth_header(token))
        assert resp.status_code == 404

    def test_unauthenticated_returns_401(self, client, db):
        audit = _make_audit(db)
        resp = client.post('/api/v1/findings', json=_valid_finding_payload(audit.id))
        assert resp.status_code == 401


# ── GET /api/findings ──────────────────────────────────────────────────────────

class TestListFindings:
    def test_admin_sees_all_findings(self, client, db, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        # seed two findings directly
        for sev in ('high', 'low'):
            db.session.add(Finding(
                audit_id=audit.id,
                title=f'{sev} finding',
                severity=sev,
                status=FindingStatus.OPEN.value,
                created_by=admin_user.id,
            ))
        db.session.commit()

        resp = client.get(f'/api/v1/findings?audit_id={audit.id}',
                          headers=_auth_header(token))
        assert resp.status_code == 200
        body = resp.get_json()
        assert body['total'] >= 2

    def test_filter_by_severity(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        db.session.add(Finding(
            audit_id=audit.id, title='Critical one', severity='critical',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        ))
        db.session.add(Finding(
            audit_id=audit.id, title='Low one', severity='low',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        ))
        db.session.commit()

        resp = client.get(f'/api/v1/findings?audit_id={audit.id}&severity=critical',
                          headers=_auth_header(token))
        assert resp.status_code == 200
        body = resp.get_json()
        assert all(f['severity'] == 'critical' for f in body['findings'])

    def test_auditor_cannot_see_unassigned_audit_findings(self, client, db, auditor_user, admin_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        # audit NOT assigned to auditor_user
        audit = _make_audit(db, assigned_to=admin_user.id)
        db.session.add(Finding(
            audit_id=audit.id, title='Hidden finding', severity='high',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        ))
        db.session.commit()

        resp = client.get(f'/api/v1/findings?audit_id={audit.id}',
                          headers=_auth_header(token))
        # Either empty list (RBAC filtering) or explicit 403
        assert resp.status_code in (200, 403)
        if resp.status_code == 200:
            assert resp.get_json()['total'] == 0


# ── GET /api/findings/<id> ─────────────────────────────────────────────────────

class TestGetFinding:
    def test_get_existing_finding_returns_200(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Test finding', severity='medium',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.get(f'/api/v1/findings/{finding.id}',
                          headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['id'] == finding.id

    def test_get_nonexistent_finding_returns_404(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        resp = client.get('/api/v1/findings/does-not-exist',
                          headers=_auth_header(token))
        assert resp.status_code == 404

    def test_auditor_blocked_from_unassigned_finding(self, client, db, auditor_user, admin_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db, assigned_to=admin_user.id)
        finding = Finding(
            audit_id=audit.id, title='Restricted', severity='low',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.get(f'/api/v1/findings/{finding.id}',
                          headers=_auth_header(token))
        assert resp.status_code == 403


# ── PUT /api/findings/<id> ─────────────────────────────────────────────────────

class TestUpdateFinding:
    def test_update_title_returns_200(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Original', severity='low',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.put(f'/api/v1/findings/{finding.id}',
                          json={'title': 'Updated title'},
                          headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['title'] == 'Updated title'

    def test_invalid_severity_enum_returns_400(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Test', severity='low',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.put(f'/api/v1/findings/{finding.id}',
                          json={'severity': 'not_a_real_severity'},
                          headers=_auth_header(token))
        assert resp.status_code == 400


# ── POST /api/findings/<id>/resolve & /close ──────────────────────────────────

class TestFindingLifecycle:
    def test_resolve_transitions_to_resolved(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Open finding', severity='medium',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.post(f'/api/v1/findings/{finding.id}/resolve',
                           headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['status'] == FindingStatus.RESOLVED.value

    def test_close_as_auditor_returns_403(self, client, db, auditor_user, admin_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db, assigned_to=auditor_user.id)
        finding = Finding(
            audit_id=audit.id, title='Close me', severity='low',
            status=FindingStatus.RESOLVED.value, created_by=auditor_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.post(f'/api/v1/findings/{finding.id}/close',
                           headers=_auth_header(token))
        assert resp.status_code == 403

    def test_close_as_audit_head_returns_200(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Resolved finding', severity='low',
            status=FindingStatus.RESOLVED.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.post(f'/api/v1/findings/{finding.id}/close',
                           headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['status'] == FindingStatus.CLOSED.value


# ── DELETE /api/findings/<id> ─────────────────────────────────────────────────

class TestDeleteFinding:
    def test_auditor_cannot_delete(self, client, db, auditor_user, admin_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db, assigned_to=auditor_user.id)
        finding = Finding(
            audit_id=audit.id, title='Delete me', severity='low',
            status=FindingStatus.OPEN.value, created_by=auditor_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.delete(f'/api/v1/findings/{finding.id}',
                             headers=_auth_header(token))
        assert resp.status_code == 403

    def test_admin_can_delete(self, client, db, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only auth mode')
        audit = _make_audit(db)
        finding = Finding(
            audit_id=audit.id, title='Deletable', severity='low',
            status=FindingStatus.OPEN.value, created_by=admin_user.id,
        )
        db.session.add(finding)
        db.session.commit()

        resp = client.delete(f'/api/v1/findings/{finding.id}',
                             headers=_auth_header(token))
        assert resp.status_code == 200
        # Confirm gone
        assert db.session.get(Finding, finding.id) is None
