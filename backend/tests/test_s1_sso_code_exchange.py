"""
Tests for finding S1:
  SSO tokens must not appear in the targetUrl query string.
  A short-lived one-time code must be used instead, exchanged server-to-server.
"""
import pytest
from unittest.mock import patch
import fakeredis


def _admin_login(client, admin_user):
    resp = client.post('/api/v1/auth/login', json={
        'username': admin_user.username,
        'password': 'AdminP@ss123',
    })
    token = (resp.get_json() or {}).get('token', '')
    return {'Authorization': f'Bearer {token}'}


class TestS1SSOTokenNotInUrl:
    """targetUrl in SSO responses must contain ?code= not ?token=."""

    SSO_ENDPOINTS = [
        ('/api/v1/integrations/aderm/sso', 'aderm'),
        ('/api/v1/integrations/prerat/sso', 'prerat'),
        ('/api/v1/integrations/arat/sso', 'arat'),
        ('/api/v1/integrations/forma/sso', 'forma'),
    ]

    def test_target_url_contains_code_not_token(self, client, admin_user, db):
        headers = _admin_login(client, admin_user)
        fake_r = fakeredis.FakeRedis()

        with patch('src.api.integrations._get_sso_redis', return_value=fake_r):
            for path, app_id in self.SSO_ENDPOINTS:
                resp = client.post(path, json={}, headers=headers)
                assert resp.status_code == 200, f"{app_id}: {resp.status_code}"
                data = resp.get_json()
                target_url = data.get('targetUrl', '')
                assert '?token=' not in target_url, (
                    f"{app_id}: targetUrl still contains ?token=: {target_url}"
                )
                assert '?code=' in target_url or '&code=' in target_url, (
                    f"{app_id}: targetUrl missing ?code= parameter: {target_url}"
                )

    def test_sso_token_still_in_body_for_backward_compat(self, client, admin_user, db):
        """The ssoToken field in the response body is acceptable (HTTPS only, not logged)."""
        headers = _admin_login(client, admin_user)
        fake_r = fakeredis.FakeRedis()

        with patch('src.api.integrations._get_sso_redis', return_value=fake_r):
            resp = client.post('/api/v1/integrations/aderm/sso', json={}, headers=headers)
        data = resp.get_json()
        assert 'ssoToken' in data, "ssoToken field missing from response body"


class TestS1CodeExchangeEndpoint:
    """POST /api/v1/integrations/exchange-code exchanges a code for the SSO token."""

    def _exchange(self, client, code, secret):
        return client.post('/api/v1/integrations/exchange-code', json={'code': code},
                           headers={'X-Integration-Secret': secret})

    def test_valid_code_returns_token(self, client, admin_user, db, app):
        headers = _admin_login(client, admin_user)
        fake_r = fakeredis.FakeRedis()
        secret = app.config.get('INTEGRATION_SHARED_SECRET', 'test-secret')

        with patch('src.api.integrations._get_sso_redis', return_value=fake_r):
            sso_resp = client.post('/api/v1/integrations/aderm/sso', json={}, headers=headers)
            data = sso_resp.get_json()
            target_url = data['targetUrl']
            # Extract code from URL
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(target_url).query)
            code = qs.get('code', [None])[0]
            assert code is not None

            exchange_resp = self._exchange(client, code, secret)
        assert exchange_resp.status_code == 200
        assert 'token' in exchange_resp.get_json()

    def test_code_is_single_use(self, client, admin_user, db, app):
        """A code must be deleted after first use — second exchange returns 404."""
        headers = _admin_login(client, admin_user)
        fake_r = fakeredis.FakeRedis()
        secret = app.config.get('INTEGRATION_SHARED_SECRET', 'test-secret')

        with patch('src.api.integrations._get_sso_redis', return_value=fake_r):
            sso_resp = client.post('/api/v1/integrations/aderm/sso', json={}, headers=headers)
            from urllib.parse import urlparse, parse_qs
            qs = parse_qs(urlparse(sso_resp.get_json()['targetUrl']).query)
            code = qs['code'][0]

            self._exchange(client, code, secret)  # first use — OK
            resp2 = self._exchange(client, code, secret)  # second use — must fail
        assert resp2.status_code == 404

    def test_exchange_requires_integration_secret(self, client, admin_user, db):
        resp = client.post('/api/v1/integrations/exchange-code', json={'code': 'bogus'})
        assert resp.status_code == 401

    def test_invalid_code_returns_404(self, client, admin_user, db, app):
        secret = app.config.get('INTEGRATION_SHARED_SECRET', 'test-secret')
        fake_r = fakeredis.FakeRedis()
        with patch('src.api.integrations._get_sso_redis', return_value=fake_r):
            resp = self._exchange(client, 'nonexistent-code', secret)
        assert resp.status_code == 404
