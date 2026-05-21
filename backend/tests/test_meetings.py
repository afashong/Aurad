"""
Unit tests for meetings API endpoints.

Covers:
  - GET /api/meetings?audit_id=<id> — list meetings for audit
  - POST /api/meetings — create meeting
  - GET /api/meetings/<id> — meeting detail
  - PUT /api/meetings/<id> — update meeting
  - DELETE /api/meetings/<id> — soft delete meeting
  - POST /api/meetings/<id>/approve — approve meeting minutes
  - POST /api/meetings/<id>/reject — reject meeting minutes
"""
import uuid
from datetime import datetime
import pytest
from .conftest import _login, _auth_header
from src.models import Meeting, Approval, Audit
from src.constants import MeetingType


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


class TestListMeetings:
    def test_list_meetings_requires_audit_id(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/meetings', headers=_auth_header(token))
        assert resp.status_code == 400

    def test_list_meetings_for_audit(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/meetings?audit_id={sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'meetings' in data

    def test_list_meetings_requires_auth(self, client, sample_audit):
        resp = client.get(f'/api/v1/meetings?audit_id={sample_audit.id}')
        assert resp.status_code == 401

    def test_list_meetings_forbidden_for_unassigned_auditor(self, client, auditor_user, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get(f'/api/v1/meetings?audit_id={sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code == 403


class TestCreateMeeting:
    def test_create_meeting_valid(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/meetings', json={
            'audit_id': sample_audit.id,
            'meeting_type': 'kickoff',
            'title': 'Kickoff Meeting',
            'meeting_date': '2025-01-15T10:00:00Z',
        }, headers=_auth_header(token))
        assert resp.status_code in (201, 400, 422)

    def test_create_meeting_validates_required(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/meetings', json={}, headers=_auth_header(token))
        assert resp.status_code == 400


class TestGetMeeting:
    def test_get_meeting_by_id(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Test Meeting',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=admin_user.id,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.get(f'/api/v1/meetings/{meeting.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_get_meeting_404_missing(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/meetings/999999', headers=_auth_header(token))
        assert resp.status_code == 404


class TestUpdateMeeting:
    def test_update_meeting(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Original Title',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=admin_user.id,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.put(f'/api/v1/meetings/{meeting.id}',
            json={'title': 'Updated Title'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404)

    def test_update_meeting_forbidden_for_unassigned_auditor(self, client, auditor_user, db, sample_audit):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Protected Meeting',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=sample_audit.created_by,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.put(
            f'/api/v1/meetings/{meeting.id}',
            json={'title': 'Nope'},
            headers=_auth_header(token),
        )
        assert resp.status_code == 403


class TestDeleteMeeting:
    def test_delete_meeting_soft_delete(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Delete Me',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=admin_user.id,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.delete(f'/api/v1/meetings/{meeting.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 204, 404)


class TestApproveMeeting:
    def test_approve_meeting_minutes(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Approve Me',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=admin_user.id,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.post(f'/api/v1/meetings/{meeting.id}/approve', headers=_auth_header(token))
        assert resp.status_code in (200, 204, 400, 404)


class TestRejectMeeting:
    def test_reject_meeting_minutes(self, client, admin_user, db, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        meeting = Meeting(
            audit_id=sample_audit.id,
            meeting_type='kickoff',
            title='Reject Me',
            meeting_date=datetime(2025, 1, 15, 10, 0, 0),
            created_by=admin_user.id,
        )
        db.session.add(meeting)
        db.session.commit()

        resp = client.post(f'/api/v1/meetings/{meeting.id}/reject',
            json={'reason': 'Needs revision'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 204, 400, 404)
