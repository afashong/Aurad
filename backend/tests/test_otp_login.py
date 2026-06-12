from datetime import datetime, timedelta
from unittest.mock import patch

from src.models import LoginOtp, User, db as _db
from src.constants import UserRole


def test_send_otp_is_generic_for_unknown_email(client):
    resp = client.post('/api/v1/auth/send-otp', json={'email': 'missing@example.com'})

    assert resp.status_code == 200
    assert 'If an active AURA account exists' in resp.get_json()['message']
    assert LoginOtp.query.count() == 0


def test_send_otp_hashes_code_and_sends_email(client, auditor_user):
    with patch('src.api.auth._generate_otp', return_value='123456'), \
         patch('src.api.auth.EmailService.send_login_otp', return_value=True) as send_mail:
        resp = client.post('/api/v1/auth/send-otp', json={'email': auditor_user.email.upper()})

    assert resp.status_code == 200
    otp = LoginOtp.query.filter_by(email=auditor_user.email.lower()).one()
    assert otp.code_hash != '123456'
    assert len(otp.code_hash) == 64
    assert otp.attempts == 0
    send_mail.assert_called_once()


def test_send_otp_invalidates_previous_unused_codes(client, auditor_user):
    with patch('src.api.auth._generate_otp', return_value='111111'), \
         patch('src.api.auth.EmailService.send_login_otp', return_value=True):
        client.post('/api/v1/auth/send-otp', json={'email': auditor_user.email})

    with patch('src.api.auth._generate_otp', return_value='222222'), \
         patch('src.api.auth.EmailService.send_login_otp', return_value=True):
        client.post('/api/v1/auth/send-otp', json={'email': auditor_user.email})

    assert LoginOtp.query.filter_by(email=auditor_user.email.lower(), used_at=None).count() == 1
    old_resp = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '111111',
    })
    assert old_resp.status_code == 401

    new_resp = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '222222',
    })
    assert new_resp.status_code == 200


def test_verify_login_otp_consumes_code_and_sets_session_cookies(client, auditor_user):
    with patch('src.api.auth._generate_otp', return_value='123456'), \
         patch('src.api.auth.EmailService.send_login_otp', return_value=True):
        client.post('/api/v1/auth/send-otp', json={'email': auditor_user.email})

    resp = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '123456',
    })

    assert resp.status_code == 200
    body = resp.get_json()
    assert body['token']
    assert body['user']['email'] == auditor_user.email
    cookies = resp.headers.getlist('Set-Cookie')
    assert any(c.startswith('aura_token=') for c in cookies)
    assert any(c.startswith('aura_refresh=') for c in cookies)

    otp = LoginOtp.query.filter_by(email=auditor_user.email.lower()).one()
    assert otp.used_at is not None

    replay = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '123456',
    })
    assert replay.status_code == 401


def test_verify_login_otp_caps_wrong_attempts(client, auditor_user):
    with patch('src.api.auth._generate_otp', return_value='123456'), \
         patch('src.api.auth.EmailService.send_login_otp', return_value=True):
        client.post('/api/v1/auth/send-otp', json={'email': auditor_user.email})

    for _ in range(5):
        resp = client.post('/api/v1/auth/verify-login-otp', json={
            'email': auditor_user.email,
            'code': '000000',
        })
        assert resp.status_code == 401

    locked = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '123456',
    })
    assert locked.status_code == 429


def test_verify_login_otp_rejects_expired_code(client, auditor_user):
    otp = LoginOtp(
        email=auditor_user.email.lower(),
        code_hash='0' * 64,
        expires_at=datetime.utcnow() - timedelta(minutes=1),
        attempts=0,
    )
    _db.session.add(otp)
    _db.session.commit()

    resp = client.post('/api/v1/auth/verify-login-otp', json={
        'email': auditor_user.email,
        'code': '123456',
    })
    assert resp.status_code == 401


def test_inactive_users_do_not_receive_otp(client, db):
    user = User(
        username='inactive.auditor',
        email='inactive.auditor@ecobank.com',
        first_name='Inactive',
        last_name='Auditor',
        role=UserRole.AUDITOR,
        department='Internal Audit',
        is_active=False,
    )
    _db.session.add(user)
    _db.session.commit()

    with patch('src.api.auth.EmailService.send_login_otp') as send_mail:
        resp = client.post('/api/v1/auth/send-otp', json={'email': user.email})

    assert resp.status_code == 200
    assert LoginOtp.query.count() == 0
    send_mail.assert_not_called()
