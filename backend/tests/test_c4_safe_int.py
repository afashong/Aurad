"""
Tests for finding C4:
  Non-integer query params (page=abc, limit=xyz) must not cause HTTP 500.
  Verifies both the safe_int helper unit and the evidence list endpoint integration.
"""
import pytest
from src.api._helpers import safe_int


# ── Unit tests for safe_int ────────────────────────────────────────────────────

class TestSafeInt:
    def test_valid_integer_string(self):
        assert safe_int('5', default=1) == 5

    def test_invalid_string_returns_default(self):
        assert safe_int('abc', default=1) == 1

    def test_none_returns_default(self):
        assert safe_int(None, default=1) == 1

    def test_float_string_returns_default(self):
        assert safe_int('3.14', default=1) == 1

    def test_min_clamp(self):
        assert safe_int('0', default=1, min_val=1) == 1

    def test_max_clamp(self):
        assert safe_int('500', default=20, max_val=200) == 200

    def test_valid_int_within_bounds(self):
        assert safe_int('50', default=20, min_val=1, max_val=200) == 50


# ── Integration: evidence list endpoint must return 200 on bad page param ─────

class TestC4EvidenceEndpoint:
    def test_non_integer_page_returns_200(self, client, admin_user, db):
        """
        Before fix: int('abc') raises ValueError → unhandled 500.
        After fix:  safe_int('abc', default=1) → uses default, returns 200.
        """
        resp = client.post('/api/v1/auth/login', json={
            'username': admin_user.username, 'password': 'AdminP@ss123'
        })
        token = (resp.get_json() or {}).get('token', '')
        headers = {'Authorization': f'Bearer {token}'}

        resp = client.get('/api/v1/evidence?page=abc&limit=xyz', headers=headers)
        assert resp.status_code == 200, (
            f"Expected 200 for non-integer page param, got {resp.status_code}"
        )

    def test_non_integer_limit_returns_200(self, client, admin_user, db):
        resp = client.post('/api/v1/auth/login', json={
            'username': admin_user.username, 'password': 'AdminP@ss123'
        })
        token = (resp.get_json() or {}).get('token', '')
        headers = {'Authorization': f'Bearer {token}'}

        resp = client.get('/api/v1/evidence?limit=notanumber', headers=headers)
        assert resp.status_code == 200
