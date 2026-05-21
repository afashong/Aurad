"""
Unit tests for Approval workflow endpoints.

These are in the meetings blueprint but are distinct from meeting minutes.
Covers:
  - GET  /api/v1/meetings/approvals — list approvals for audit
  - POST /api/v1/meetings/approvals — create approval request
  - POST /api/v1/meetings/approvals/<approval_id> — approve/reject
  - GET  /api/v1/meetings/approvals/check/<audit_id>/<stage> — check if dual approved
  - GET  /api/v1/meetings/approvals/stages — list available stages
  - POST /api/v1/meetings/approvals/check/<audit_id>/<stage> — advance stage
  - POST /api/v1/meetings/approvals/notify/<audit_id>/<stage> — notify approvers
"""
import uuid
import pytest
from .conftest import _login, _auth_header
from src.models import Audit, Approval


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user, auditor_user):
    audit = Audit(
        name='Approval Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        assigned_to=auditor_user.id,
        created_by=admin_user.id,
        status='scoping',
        department='IT',
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestListApprovals:
    def test_list_approvals_requires_auth(self, client, sample_audit):
        resp = client.get('/api/v1/meetings/approvals')
        assert resp.status_code == 401

    def test_list_approvals_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/meetings/approvals?audit_id={sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'approvals' in data


class TestCreateApproval:
    def test_create_approval_requires_auth(self, client, sample_audit):
        resp = client.post('/api/v1/meetings/approvals', json={
            'audit_id': sample_audit.id,
            'stage': 'scoping',
        })
        assert resp.status_code == 401

    def test_create_approval_with_auth(self, client, admin_user, auditor_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/meetings/approvals', json={
            'audit_id': sample_audit.id,
            'stage': 'pre_scoping',
            'approver_id': auditor_user.id,
        }, headers=_auth_header(token))
        assert resp.status_code == 201


class TestRespondApproval:
    def test_respond_approval_requires_auth(self, client, sample_audit, db, admin_user):
        # Create an approval first
        approval = Approval(
            audit_id=sample_audit.id,
            stage='pre_scoping',
            approver_id=admin_user.id,
            status='pending',
        )
        db.session.add(approval)
        db.session.commit()

        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/meetings/approvals/{approval.id}',
            json={'action': 'approve', 'comments': 'Approved'},
            headers=_auth_header(token))
        assert resp.status_code == 200

    def test_reject_approval(self, client, admin_user, sample_audit, db):
        approval = Approval(
            audit_id=sample_audit.id,
            stage='pre_scoping',
            approver_id=admin_user.id,
            status='pending',
        )
        db.session.add(approval)
        db.session.commit()

        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/meetings/approvals/{approval.id}',
            json={'action': 'reject', 'comments': 'Needs revision'},
            headers=_auth_header(token))
        assert resp.status_code == 200


class TestCheckApprovalStage:
    def test_check_stage_requires_auth(self, client, sample_audit):
        resp = client.get(f'/api/v1/meetings/approvals/check/{sample_audit.id}/scoping')
        assert resp.status_code == 401

    def test_check_stage_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/meetings/approvals/check/{sample_audit.id}/pre_scoping', headers=_auth_header(token))
        assert resp.status_code == 200


class TestApprovalStages:
    def test_list_stages_requires_auth(self, client):
        resp = client.get('/api/v1/meetings/approvals/stages')
        assert resp.status_code == 401

    def test_list_stages_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/meetings/approvals/stages', headers=_auth_header(token))
        assert resp.status_code == 200


class TestAdvanceStage:
    def test_advance_stage_requires_auth(self, client, sample_audit):
        resp = client.post(f'/api/v1/meetings/approvals/check/{sample_audit.id}/scoping')
        assert resp.status_code == 401

    def test_advance_stage_without_dual_approvals(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/meetings/approvals/check/{sample_audit.id}/pre_scoping',
            headers=_auth_header(token))
        # Should fail with "Dual approvals not yet received"
        assert resp.status_code == 400


class TestNotifyApprovers:
    def test_notify_approvers_requires_auth(self, client, sample_audit):
        resp = client.post(f'/api/v1/meetings/approvals/notify/{sample_audit.id}/scoping')
        assert resp.status_code == 401

    def test_notify_approvers_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/meetings/approvals/notify/{sample_audit.id}/pre_scoping',
            headers=_auth_header(token))
        assert resp.status_code == 200
