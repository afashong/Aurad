"""
Unit tests for user management endpoints.

Covers:
  - GET /api/users/team — department colleagues (all authenticated)
  - GET /api/users — list all users (super_admin only)
  - POST /api/users — create user (super_admin only)
  - GET /api/users/<id> — user detail (admin/audit_head)
  - PUT /api/users/<id> — update user (admin/own profile)
  - DELETE /api/users/<id> — deactivate user (super_admin only)
  - GET /api/users/permissions — role permissions
"""
import pytest
from .conftest import _login, _auth_header
from src.models.user import User
from src.models.audit_access_log import AuditAccessLog
from src.models.role_permission import RolePermission
from src.constants import UserRole


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


class TestGetTeam:
    def test_team_returns_colleagues(self, client, admin_user, auditor_user, db):
        """Auditor should see admin in same department if any."""
        admin_user.department = 'IT'
        auditor_user.department = 'IT'
        db.session.commit()

        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get('/api/v1/users/team', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'users' in data

    def test_team_empty_for_no_department(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        auditor_user.department = None
        resp = client.get('/api/v1/users/team', headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json()['users'] == []

    def test_team_requires_auth(self, client):
        resp = client.get('/api/v1/users/team')
        assert resp.status_code == 401


class TestListUsers:
    def test_list_users_super_admin_only(self, client, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/users', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'users' in data or 'data' in data

    def test_list_users_auditor_forbidden(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get('/api/v1/users', headers=_auth_header(token))
        assert resp.status_code in (403, 404)


class TestCreateUser:
    def test_create_user_validates_required_fields(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/users', json={}, headers=_auth_header(token))
        assert resp.status_code in (400, 422)

    def test_create_user_duplicate_username(self, client, admin_user, auditor_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/users', json={
            'username': auditor_user.username,
            'email': 'new@test.com',
            'first_name': 'New',
            'last_name': 'User',
            'role': 'auditor',
            'department': 'IT',
        }, headers=_auth_header(token))
        assert resp.status_code in (400, 409, 422)


class TestGetUser:
    def test_get_user_by_id(self, client, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/users/{auditor_user.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert data.get('username') == auditor_user.username

    def test_get_user_404_missing(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/users/999999', headers=_auth_header(token))
        assert resp.status_code == 404


class TestUpdateUser:
    def test_update_user_own_profile(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.put(f'/api/v1/users/{admin_user.id}',
            json={'first_name': 'Updated'},
            headers=_auth_header(token))
        assert resp.status_code == 200

    def test_update_user_forbidden_other(self, client, admin_user, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.put(f'/api/v1/users/{admin_user.id}',
            json={'first_name': 'Hacked'},
            headers=_auth_header(token))
        assert resp.status_code in (403, 404)


class TestDeleteUser:
    def test_delete_user_super_admin_only(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        user = User(
            username='to.delete',
            email='delete@test.com',
            first_name='To',
            last_name='Delete',
            role=UserRole.AUDITOR,
            department='IT',
            is_active=True,
        )
        user.set_password('Test@123')
        db.session.add(user)
        db.session.commit()

        resp = client.delete(f'/api/v1/users/{user.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 204)

    def test_delete_user_auditor_forbidden(self, client, auditor_user, db):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.delete(f'/api/v1/users/{auditor_user.id}', headers=_auth_header(token))
        assert resp.status_code in (403, 404)


class TestEraseUser:
    def test_erase_user_anonymizes_pii(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        user = User(
            username='pii.user',
            email='pii.user@test.com',
            first_name='PII',
            last_name='User',
            role=UserRole.AUDITOR,
            department='IT',
            is_active=True,
            employee_id='EMP-123',
            bio='sensitive profile data',
        )
        user.set_password('Test@123')
        db.session.add(user)
        db.session.commit()

        resp = client.post(
            f'/api/v1/users/{user.id}/erase',
            json={'confirm': 'ERASE'},
            headers=_auth_header(token),
        )

        assert resp.status_code == 200
        db.session.refresh(user)
        assert user.erased_at is not None
        assert user.is_active is False
        assert user.username == f'erased-{user.id}'
        assert user.email == f'erased-{user.id}@erased.invalid'
        assert user.first_name == 'Erased'
        assert user.last_name == 'User'
        assert user.password_hash is None
        assert user.employee_id is None
        assert user.bio is None

    def test_erase_user_requires_confirmation(self, client, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')

        resp = client.post(
            f'/api/v1/users/{auditor_user.id}/erase',
            json={'confirm': 'DELETE'},
            headers=_auth_header(token),
        )

        assert resp.status_code == 400

    def test_erased_user_audit_log_does_not_return_original_pii(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        user = User(
            username='logged.user',
            email='logged.user@test.com',
            first_name='Logged',
            last_name='User',
            role=UserRole.AUDITOR,
            department='IT',
            is_active=True,
        )
        user.set_password('Test@123')
        db.session.add(user)
        db.session.commit()
        AuditAccessLog.log_access(
            user_id=user.id,
            resource_type='users',
            action='read',
            success=True,
        )

        resp = client.post(
            f'/api/v1/users/{user.id}/erase',
            json={'confirm': 'ERASE'},
            headers=_auth_header(token),
        )

        assert resp.status_code == 200
        log = AuditAccessLog.query.filter_by(user_id=user.id, action='read').first()
        assert log.to_dict()['username'] == f'erased-{user.id}'

    def test_erased_user_cannot_be_updated_or_activated(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        user = User(
            username='erased.target',
            email='erased.target@test.com',
            first_name='Erase',
            last_name='Target',
            role=UserRole.AUDITOR,
            department='IT',
            is_active=True,
        )
        user.set_password('Test@123')
        db.session.add(user)
        db.session.commit()

        resp = client.post(
            f'/api/v1/users/{user.id}/erase',
            json={'confirm': 'ERASE'},
            headers=_auth_header(token),
        )
        assert resp.status_code == 200

        update_resp = client.put(
            f'/api/v1/users/{user.id}',
            json={'firstName': 'Restored'},
            headers=_auth_header(token),
        )
        activate_resp = client.post(
            f'/api/v1/users/{user.id}/activate',
            headers=_auth_header(token),
        )

        assert update_resp.status_code == 409
        assert activate_resp.status_code == 409


class TestUserPermissions:
    def test_permissions_returns_role_scoped(self, client, admin_user, auditor_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/users/permissions', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'permissions' in data or 'data' in data
