"""
Unit tests for reports API endpoints.

Covers:
  - GET /api/reports — list reports (role-based visibility)
  - GET /api/reports/<id> — report detail
  - POST /api/reports — create draft report
  - PUT /api/reports/<id> — update report
  - DELETE /api/reports/<id> — delete draft report
  - GET /api/reports/pending-approvals — reports awaiting approval
  - POST /api/reports/<id>/submit — submit for approval
  - POST /api/reports/<id>/approve — approve report (audit_head)
  - POST /api/reports/<id>/reject — reject report (audit_head)
"""
import uuid
import pytest
from .conftest import _login, _auth_header
from src.models.report import Report
from src.models.audit import Audit
from src.models.user import User
from src.constants import UserRole, ReportStatus


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='retail_banking',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestListReports:
    def test_list_reports_auditor_sees_own(self, client, auditor_user, db, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get('/api/v1/reports', headers=_auth_header(token))
        assert resp.status_code == 200

    def test_list_reports_admin_sees_all(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/reports', headers=_auth_header(token))
        assert resp.status_code == 200

    def test_list_reports_requires_auth(self, client):
        resp = client.get('/api/v1/reports')
        assert resp.status_code == 401


class TestGetReport:
    def test_get_report_by_id(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='Test Report',
            report_type='draft',
            audit_id=sample_audit.id,
            status='draft',
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.get(f'/api/v1/reports/{report.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json().get('title') == 'Test Report'

    def test_get_report_404_missing(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/reports/999999', headers=_auth_header(token))
        assert resp.status_code == 404


class TestCreateReport:
    def test_create_report_draft(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/reports', json={
            'title': 'New Report',
            'auditId': sample_audit.id,
            'reportType': 'draft',
            'content': 'Draft content',
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 201)

    def test_create_report_validates_required(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/reports', json={}, headers=_auth_header(token))
        assert resp.status_code in (400, 422)


class TestUpdateReport:
    def test_update_report_title(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='Original',
            report_type='draft',
            audit_id=sample_audit.id,
            status='draft',
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.put(f'/api/v1/reports/{report.id}',
            json={'title': 'Updated'},
            headers=_auth_header(token))
        assert resp.status_code == 200

    def test_audit_head_cannot_update_report_outside_department(self, client, db, admin_user, sample_audit):
        head = User(
            username='other.head',
            email='other.head@ecobank.com',
            first_name='Other',
            last_name='Head',
            role=UserRole.AUDIT_HEAD,
            department='Other Department',
            is_active=True,
        )
        head.set_password('HeadP@ss123')
        db.session.add(head)
        report = Report(
            title='Protected',
            report_type='draft',
            audit_id=sample_audit.id,
            status='draft',
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        token = _get_token(client, head, 'HeadP@ss123')
        resp = client.put(
            f'/api/v1/reports/{report.id}',
            json={'title': 'Nope'},
            headers=_auth_header(token),
        )
        assert resp.status_code == 403


class TestDeleteReport:
    def test_delete_draft_report(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='To Delete',
            report_type='draft',
            audit_id=sample_audit.id,
            status='draft',
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.delete(f'/api/v1/reports/{report.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 204)


class TestPendingApprovals:
    def test_pending_approvals_audit_head(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/reports/pending-approvals', headers=_auth_header(token))
        assert resp.status_code == 200


class TestSubmitReport:
    def test_submit_draft_for_approval(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='Submit Me',
            report_type='draft',
            audit_id=sample_audit.id,
            status='draft',
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.post(f'/api/v1/reports/{report.id}/submit', headers=_auth_header(token))
        assert resp.status_code in (200, 204)


class TestApproveRejectReport:
    def test_approve_submitted_report(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='Ready to Approve',
            report_type='draft',
            audit_id=sample_audit.id,
            status=ReportStatus.SUBMITTED,
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.post(f'/api/v1/reports/{report.id}/approve', headers=_auth_header(token))
        assert resp.status_code in (200, 204)

    def test_reject_submitted_report(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        report = Report(
            title='Ready to Reject',
            report_type='draft',
            audit_id=sample_audit.id,
            status=ReportStatus.SUBMITTED,
            created_by=admin_user.id,
        )
        db.session.add(report)
        db.session.commit()

        resp = client.post(f'/api/v1/reports/{report.id}/reject',
            json={'reason': 'Needs revision'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 204)
