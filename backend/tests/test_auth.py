"""
Unit tests for authentication endpoints.

Covers:
  - POST /api/auth/login — success, wrong password, unknown user, inactive user
  - POST /api/auth/logout
  - GET  /api/auth/verify — valid token, expired/missing token
  - GET  /api/auth/permissions — returns correct role-scoped permissions
  - Middleware: require_auth rejects missing/invalid tokens
  - Middleware: require_role rejects insufficient role
"""
import pytest
import pyotp
from http.cookies import SimpleCookie
from .conftest import _get_token, _login, _auth_header


class TestLogin:
    def test_login_success(self, client, admin_user):
        resp = _login(client, admin_user.username, 'AdminP@ss123')
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'user' in data
        assert data['user']['username'] == admin_user.username
        assert data['user']['role'] == 'super_admin'

    def test_refresh_cookie_is_scoped_to_api_root(self, client, admin_user):
        resp = _login(client, admin_user.username, 'AdminP@ss123')
        assert resp.status_code == 200
        cookies = resp.headers.getlist('Set-Cookie')
        refresh_cookie = next(c for c in cookies if c.startswith('aura_refresh='))
        assert 'Path=/api;' in refresh_cookie

    def test_login_sets_readable_csrf_cookie(self, client, admin_user):
        resp = _login(client, admin_user.username, 'AdminP@ss123')
        assert resp.status_code == 200
        cookies = resp.headers.getlist('Set-Cookie')
        csrf_cookie = next(c for c in cookies if c.startswith('aura_csrf='))
        assert 'Path=/;' in csrf_cookie
        assert 'SameSite=Strict' in csrf_cookie
        assert 'HttpOnly' not in csrf_cookie

    def test_cookie_authenticated_write_requires_csrf_header(self, client, admin_user):
        login = _login(client, admin_user.username, 'AdminP@ss123')
        assert login.status_code == 200

        missing = client.post('/api/v1/auth/logout')
        assert missing.status_code == 403
        assert missing.get_json()['error'] == 'Missing or invalid CSRF token'

        parsed = SimpleCookie()
        for cookie in login.headers.getlist('Set-Cookie'):
            parsed.load(cookie)
        csrf_token = parsed['aura_csrf'].value

        ok = client.post('/api/v1/auth/logout', headers={'X-CSRF-Token': csrf_token})
        assert ok.status_code == 200

    def test_login_wrong_password(self, client, admin_user):
        resp = _login(client, admin_user.username, 'wrongpassword')
        assert resp.status_code == 401

    def test_login_unknown_user(self, client):
        resp = _login(client, 'nobody', 'irrelevant')
        assert resp.status_code == 401

    def test_login_missing_username(self, client):
        resp = client.post('/api/v1/auth/login', json={'password': 'x'})
        assert resp.status_code in (400, 401, 422)

    def test_login_inactive_user(self, client, db, auditor_user):
        auditor_user.is_active = False
        db.session.commit()
        resp = _login(client, auditor_user.username, 'AuditorP@ss123')
        assert resp.status_code in (401, 403)
        # restore
        auditor_user.is_active = True
        db.session.commit()


class TestTokenVerify:
    def test_verify_valid_token(self, client, admin_user):
        login = _login(client, admin_user.username, 'AdminP@ss123')
        token = login.get_json().get('token') or login.get_json().get('accessToken')
        if not token:
            pytest.skip('No token in login response — cookie-only auth mode')

        resp = client.get('/api/v1/auth/verify', headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json().get('valid') is True

    def test_verify_missing_token(self, client):
        resp = client.get('/api/v1/auth/verify')
        assert resp.status_code == 401

    def test_verify_garbage_token(self, client):
        resp = client.get('/api/v1/auth/verify',
                          headers=_auth_header('not.a.real.token'))
        assert resp.status_code == 401


class TestPermissionsEndpoint:
    def test_permissions_super_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.get('/api/v1/auth/permissions', headers=_auth_header(token))
        assert resp.status_code == 200
        perms = resp.get_json()['permissions']
        # super_admin must have system configure and user management
        assert 'configure' in perms.get('system', [])
        assert 'manage' in perms.get('users', [])

    def test_permissions_auditor(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.get('/api/v1/auth/permissions', headers=_auth_header(token))
        assert resp.status_code == 200
        perms = resp.get_json()['permissions']
        # auditor must NOT have user management
        assert 'manage' not in perms.get('users', [])
        # auditor must have basic audit access
        assert 'read_assigned' in perms.get('audits', [])

    def test_permissions_requires_auth(self, client):
        resp = client.get('/api/v1/auth/permissions')
        assert resp.status_code == 401


class TestRequireRole:
    def test_super_admin_endpoint_blocked_for_auditor(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        # /api/v1/system/statistics requires super_admin role
        resp = client.get('/api/v1/system/statistics', headers=_auth_header(token))
        assert resp.status_code == 403

    def test_super_admin_endpoint_allowed_for_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        if not token:
            pytest.skip('Cookie-only mode')
        resp = client.get('/api/v1/system/statistics', headers=_auth_header(token))
        assert resp.status_code == 200


class TestTwoFactorSetup:
    def test_setup_does_not_disable_existing_2fa_before_verification(self, client, db, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        old_secret = pyotp.random_base32()
        auditor_user.set_totp_secret(old_secret)
        auditor_user.totp_enabled = True
        db.session.commit()

        resp = client.post('/api/v1/auth/2fa/setup', headers=_auth_header(token))

        assert resp.status_code == 200
        db.session.refresh(auditor_user)
        assert auditor_user.totp_enabled is True
        assert auditor_user.get_totp_secret() == old_secret
        assert auditor_user.get_totp_pending_secret()

    def test_verify_setup_promotes_pending_secret(self, client, db, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        setup = client.post('/api/v1/auth/2fa/setup', headers=_auth_header(token))
        pending_secret = setup.get_json()['secret']
        code = pyotp.TOTP(pending_secret).now()

        resp = client.post(
            '/api/v1/auth/2fa/verify-setup',
            headers=_auth_header(token),
            json={'code': code},
        )

        assert resp.status_code == 200
        db.session.refresh(auditor_user)
        assert auditor_user.totp_enabled is True
        assert auditor_user.get_totp_secret() == pending_secret
        assert auditor_user.get_totp_pending_secret() is None

    def test_disable_2fa_requires_totp_code(self, client, db, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        secret = pyotp.random_base32()
        auditor_user.set_totp_secret(secret)
        auditor_user.totp_enabled = True
        db.session.commit()

        resp = client.post(
            '/api/v1/auth/2fa/disable',
            headers=_auth_header(token),
            json={'password': 'AuditorP@ss123'},
        )

        assert resp.status_code == 401
        db.session.refresh(auditor_user)
        assert auditor_user.totp_enabled is True

    def test_disable_2fa_returns_400_when_not_enabled(self, client, db, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        auditor_user.totp_enabled = False
        auditor_user.set_totp_secret(None)
        db.session.commit()

        resp = client.post(
            '/api/v1/auth/2fa/disable',
            headers=_auth_header(token),
            json={'password': 'AuditorP@ss123', 'code': '123456'},
        )

        assert resp.status_code == 400
        assert 'not enabled' in resp.get_json()['error']

    def test_disable_2fa_accepts_password_and_totp_code(self, client, db, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        secret = pyotp.random_base32()
        auditor_user.set_totp_secret(secret)
        auditor_user.totp_enabled = True
        db.session.commit()

        resp = client.post(
            '/api/v1/auth/2fa/disable',
            headers=_auth_header(token),
            json={'password': 'AuditorP@ss123', 'code': pyotp.TOTP(secret).now()},
        )

        assert resp.status_code == 200
        db.session.refresh(auditor_user)
        assert auditor_user.totp_enabled is False
        assert auditor_user.get_totp_secret() is None
