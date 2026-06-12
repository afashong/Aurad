"""
Tests for finding S3:
  Repeated failed TOTP attempts with a correct password must trigger a 429.
  The lockout counter resets only after full successful authentication.
  The lockout-counter reset must happen after TOTP, not after password alone.
"""
import pytest
import pyotp
from unittest.mock import patch, MagicMock

from src.models import db as _db
from src.models.user import User
from src.constants import UserRole


def _make_2fa_user(db_session, username='totp_test_user', password='TotpPass123!'):
    secret = pyotp.random_base32()
    user = User(
        username=username,
        email=f'{username}@test.local',
        first_name='TOTP',
        last_name='Tester',
        role=UserRole.AUDITOR,
        department='IT',
        is_active=True,
        totp_enabled=True,
        failed_login_attempts=0,
    )
    user.set_password(password)
    user.set_totp_secret(secret)
    db_session.session.add(user)
    db_session.session.commit()
    return user, secret


class TestS3TotpBruteForce:
    """Six consecutive failed TOTP codes must return 429."""

    def test_sixth_failed_totp_returns_429(self, client, db):
        """
        With a correct password but wrong TOTP, the 6th attempt must be 429.
        Before fix: no counter existed; unlimited TOTP guessing allowed.
        After fix:  Redis totp_fail:{user_id} counter triggers 429 at threshold.
        """
        client.application.config['USE_LOCAL_AUTH'] = True
        user, secret = _make_2fa_user(db)

        # Use a fakeredis so we don't need a real Redis server in CI
        import fakeredis
        fake_r = fakeredis.FakeRedis()

        with patch('src.api.auth._get_totp_redis', return_value=fake_r):
            for attempt in range(5):
                resp = client.post('/api/v1/auth/login', json={
                    'username': user.username,
                    'password': 'TotpPass123!',
                    'totp_code': '000000',  # always wrong
                })
                assert resp.status_code == 401, (
                    f"Attempt {attempt+1}: expected 401, got {resp.status_code}"
                )

            # 6th attempt should be blocked
            resp = client.post('/api/v1/auth/login', json={
                'username': user.username,
                'password': 'TotpPass123!',
                'totp_code': '000000',
            })
            assert resp.status_code == 429, (
                f"6th TOTP failure should return 429, got {resp.status_code}: {resp.get_json()}"
            )

    def test_successful_totp_resets_counter(self, client, db):
        """A correct TOTP code after failures resets the counter."""
        client.application.config['USE_LOCAL_AUTH'] = True
        user, secret = _make_2fa_user(db, username='totp_reset_user')

        import fakeredis
        fake_r = fakeredis.FakeRedis()

        with patch('src.api.auth._get_totp_redis', return_value=fake_r):
            # 3 failures
            for _ in range(3):
                client.post('/api/v1/auth/login', json={
                    'username': user.username,
                    'password': 'TotpPass123!',
                    'totp_code': '000000',
                })

            # Correct code
            valid_code = pyotp.TOTP(secret).now()
            resp = client.post('/api/v1/auth/login', json={
                'username': user.username,
                'password': 'TotpPass123!',
                'totp_code': valid_code,
            })
            assert resp.status_code == 200

            # Counter should be gone — another wrong code should not immediately 429
            resp2 = client.post('/api/v1/auth/login', json={
                'username': user.username,
                'password': 'TotpPass123!',
                'totp_code': '000000',
            })
            assert resp2.status_code == 401  # Not 429 — counter was reset

    def test_lockout_counter_reset_happens_after_totp_not_after_password(self, client, db):
        """
        The password-lockout counter reset must NOT fire until TOTP succeeds.
        Before fix: reset fired after correct password → counter always 0 → no lockout.
        """
        client.application.config['USE_LOCAL_AUTH'] = True
        user, secret = _make_2fa_user(db, username='totp_order_user')
        # Pre-set 4 failed_login_attempts so the next failure would lock
        user.failed_login_attempts = 4
        db.session.commit()

        import fakeredis
        fake_r = fakeredis.FakeRedis()

        with patch('src.api.auth._get_totp_redis', return_value=fake_r):
            # Wrong TOTP — password is correct; without the fix, failed_login_attempts
            # would be reset to 0 here, defeating the lockout
            client.post('/api/v1/auth/login', json={
                'username': user.username,
                'password': 'TotpPass123!',
                'totp_code': '000000',
            })

        db.session.refresh(user)
        # failed_login_attempts must NOT have been reset to 0 after TOTP failure
        assert user.failed_login_attempts > 0, (
            "failed_login_attempts was reset to 0 after password success + TOTP failure — "
            "the counter reset is happening too early"
        )

    def test_counter_at_threshold_blocks_before_valid_totp(self, client, db):
        client.application.config['USE_LOCAL_AUTH'] = True
        user, secret = _make_2fa_user(db, username='totp_threshold_user')

        import fakeredis
        fake_r = fakeredis.FakeRedis()
        fake_r.set(f'aura:totp_fail:{user.id}', 5)

        with patch('src.api.auth._get_totp_redis', return_value=fake_r):
            valid_code = pyotp.TOTP(secret).now()
            resp = client.post('/api/v1/auth/login', json={
                'username': user.username,
                'password': 'TotpPass123!',
                'totp_code': valid_code,
            })

        assert resp.status_code == 429
