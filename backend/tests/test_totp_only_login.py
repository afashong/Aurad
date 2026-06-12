"""
Tests for the passwordless /auth/totp-login endpoint.

Users with 2FA enabled can authenticate using only their username and a
TOTP (or backup) code — no password is required or checked.
"""
import pyotp
import fakeredis
from unittest.mock import patch

from .test_s3_totp_lockout import _make_2fa_user

_GENERIC_ERROR = 'Invalid username or authentication code'


def test_totp_login_succeeds_with_valid_code(client, db):
    user, secret = _make_2fa_user(db, username='totp_login_user')

    code = pyotp.TOTP(secret).now()
    resp = client.post('/api/v1/auth/totp-login', json={
        'username': user.username,
        'code': code,
    })

    assert resp.status_code == 200
    body = resp.get_json()
    assert body['token']
    assert body['user']['username'] == user.username
    cookies = resp.headers.getlist('Set-Cookie')
    assert any(c.startswith('aura_token=') for c in cookies)
    assert any(c.startswith('aura_refresh=') for c in cookies)


def test_totp_login_accepts_backup_code(client, db):
    user, secret = _make_2fa_user(db, username='totp_login_backup')

    from src.api.auth import _generate_backup_codes
    plain_codes, hashed_codes = _generate_backup_codes()
    user.totp_backup_codes = hashed_codes
    db.session.commit()

    resp = client.post('/api/v1/auth/totp-login', json={
        'username': user.username,
        'code': plain_codes[0],
    })

    assert resp.status_code == 200
    assert resp.get_json()['user']['username'] == user.username


def test_totp_login_rejects_wrong_code(client, db):
    user, secret = _make_2fa_user(db, username='totp_login_wrong')

    resp = client.post('/api/v1/auth/totp-login', json={
        'username': user.username,
        'code': '000000',
    })

    assert resp.status_code == 401
    assert resp.get_json()['error'] == _GENERIC_ERROR


def test_totp_login_rejects_users_without_2fa(client, auditor_user):
    resp = client.post('/api/v1/auth/totp-login', json={
        'username': auditor_user.username,
        'code': '123456',
    })

    assert resp.status_code == 401
    assert resp.get_json()['error'] == _GENERIC_ERROR


def test_totp_login_rejects_unknown_username(client):
    resp = client.post('/api/v1/auth/totp-login', json={
        'username': 'no-such-user',
        'code': '123456',
    })

    assert resp.status_code == 401
    assert resp.get_json()['error'] == _GENERIC_ERROR


def test_totp_login_requires_username_and_code(client):
    resp = client.post('/api/v1/auth/totp-login', json={'username': 'someone'})
    assert resp.status_code == 400

    resp = client.post('/api/v1/auth/totp-login', json={'code': '123456'})
    assert resp.status_code == 400


def test_totp_login_locks_out_after_repeated_failures(client, db):
    user, secret = _make_2fa_user(db, username='totp_login_lockout')

    fake_r = fakeredis.FakeRedis()
    with patch('src.api.auth._get_totp_redis', return_value=fake_r):
        for _ in range(5):
            resp = client.post('/api/v1/auth/totp-login', json={
                'username': user.username,
                'code': '000000',
            })
            assert resp.status_code == 401

        locked = client.post('/api/v1/auth/totp-login', json={
            'username': user.username,
            'code': pyotp.TOTP(secret).now(),
        })
        assert locked.status_code == 429
