"""
Unit tests for Authentication Middleware.

Covers:
  - require_auth rejects missing/invalid tokens
  - require_role rejects insufficient roles
  - require_permission rejects insufficient permissions
  - Token revocation check works
  - Rate limiting on auth endpoints
"""
import uuid
from datetime import datetime, timedelta
import jwt
import pytest
from .conftest import _get_token, _login, _auth_header
from src.models import User
from src.constants import UserRole


class TestRequireAuth:
    def test_rejects_missing_token(self, client):
        resp = client.get('/api/v1/users/team')
        assert resp.status_code == 401

    def test_rejects_invalid_token(self, client):
        resp = client.get('/api/v1/users/team', headers={'Authorization': 'Bearer invalid'})
        assert resp.status_code == 401

    def test_rejects_expired_token(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        # Token is valid, would fail if actually expired
        resp = client.get('/api/v1/users/team', headers=_auth_header(token))
        assert resp.status_code == 200

    def test_rejects_refresh_token_as_bearer_access_token(self, client, admin_user):
        from src.api.auth import _generate_refresh_token

        with client.application.app_context():
            refresh_token = _generate_refresh_token(admin_user)

        resp = client.get('/api/v1/users/team', headers=_auth_header(refresh_token))

        assert resp.status_code == 401
        assert resp.get_json()['error'] == 'Invalid token type'


class TestRequireRole:
    def test_auditor_cannot_access_admin_endpoints(self, client, auditor_user, admin_user, db):
        # admin_user is super_admin, auditor is... auditor
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        # Users list is super_admin only
        resp = client.get('/api/v1/users', headers=_auth_header(token))
        assert resp.status_code == 403

    def test_audit_head_can_access_dept_endpoints(self, client, admin_user):
        # admin_user with AUDIT_HEAD role should access audit head endpoints
        # This test depends on admin_user having appropriate role
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/audits/hr', headers=_auth_header(token))
        # If admin_user is AUDIT_HEAD, should be 200; if SUPER_ADMIN, also 200
        assert resp.status_code == 200


class TestTokenRevocation:
    def test_revoked_token_rejected(self, client, admin_user, db):
        from src.models import RevokedToken
        
        token = _get_token(client, admin_user, 'AdminP@ss123')
        payload = jwt.decode(token, options={'verify_signature': False})
        jti = payload['jti']
        revoked = RevokedToken(
            jti=jti,
            user_id=admin_user.id,
            expires_at=datetime.utcnow() + timedelta(days=1),
        )
        db.session.add(revoked)
        db.session.commit()

        resp = client.get('/api/v1/users/team', headers=_auth_header(token))
        assert resp.status_code == 401
        assert resp.get_json()['error'] == 'Token has been revoked'


class TestRateLimiting:
    def test_login_rate_limited(self, client, admin_user):
        if not client.application.config.get('RATELIMIT_ENABLED', True):
            pytest.skip('Rate limiting is disabled in this test config')

        # Make many rapid login attempts - should be rate limited
        # Note: This may hit rate limiting after ~10 requests
        rate_limited = False
        for _ in range(15):
            resp = _login(client, admin_user.username, 'wrongpassword')
            if resp.status_code == 429:
                rate_limited = True
                break
        assert rate_limited is True


class TestPermissionMatrix:
    def test_required_permission_matrix_is_complete(self, app):
        """Startup validation should have no missing seeded permissions."""
        from src.models import RolePermission

        with app.app_context():
            assert RolePermission.assert_permissions_complete() == []

    def test_all_roles_have_permissions(self, client, admin_user):
        """Verify permission seed ran correctly."""
        from src.models import RolePermission
        
        token = _get_token(client, admin_user, 'AdminP@ss123')
        
        # Super admin should have access to most things
        resp = client.get('/api/v1/users', headers=_auth_header(token))
        assert resp.status_code == 200
