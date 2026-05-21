"""
Tests for finding A3:
  _verify_totp_code helper consolidates the three duplicated verify blocks
  and is the single place that handles both TOTP and backup codes.
"""
import pytest
import pyotp
import bcrypt
from unittest.mock import MagicMock, patch

from src.api.auth import _verify_totp_code


def _make_user_with_totp():
    secret = pyotp.random_base32()
    user = MagicMock()
    user.get_totp_secret.return_value = secret
    user.totp_backup_codes = None
    return user, secret


def _hash_code(code: str) -> str:
    return bcrypt.hashpw(code.encode(), bcrypt.gensalt()).decode()


class TestVerifyTotpCode:
    def test_valid_totp_code_returns_true(self):
        user, secret = _make_user_with_totp()
        valid_code = pyotp.TOTP(secret).now()
        assert _verify_totp_code(user, valid_code) is True

    def test_invalid_totp_returns_false(self):
        user, _ = _make_user_with_totp()
        assert _verify_totp_code(user, '000000') is False

    def test_valid_backup_code_returns_true_and_burns_it(self, db):
        """A valid backup code must succeed and be removed from the list."""
        user, _ = _make_user_with_totp()
        plain_code = 'ABCD1234'
        hashed = _hash_code(plain_code)
        user.totp_backup_codes = [hashed]

        with patch('src.api.auth.db') as mock_db:
            result = _verify_totp_code(user, plain_code)

        assert result is True
        # Backup code must be burned (removed)
        assert hashed not in user.totp_backup_codes

    def test_invalid_backup_code_returns_false(self):
        user, _ = _make_user_with_totp()
        user.totp_backup_codes = [_hash_code('AAAA1111')]
        assert _verify_totp_code(user, 'BBBB2222') is False

    def test_empty_backup_codes_returns_false(self):
        user, _ = _make_user_with_totp()
        user.totp_backup_codes = []
        assert _verify_totp_code(user, 'ZZZZZZZZ') is False
