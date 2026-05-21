"""
Tests for finding C1:
  DELETE /system/aderm/reconciliation/dead-letter/<id> was a no-op —
  it returned {"discarded": true} but never removed the record from the DB.
"""
import pytest
from src.models import db as _db
from src.models.webhook_delivery_log import WebhookDeliveryLog


def _admin_login(client, admin_user):
    resp = client.post('/api/v1/auth/login', json={
        'username': admin_user.username,
        'password': 'AdminP@ss123',
    })
    token = (resp.get_json() or {}).get('token', '')
    return {'Authorization': f'Bearer {token}'}


def _seed(db, status='dead_letter'):
    wl = WebhookDeliveryLog(
        source='aderm', event_type='document_approved',
        payload={'x': 1}, status=status,
    )
    db.session.add(wl)
    db.session.commit()
    return wl


class TestC1DeadLetterDiscard:
    def test_discard_removes_record_from_db(self, client, admin_user, db):
        """
        After DELETE the record must no longer exist in the database.
        Before fix: record remained; endpoint was a no-op.
        After fix:  db.session.delete(wl) removes it.
        """
        headers = _admin_login(client, admin_user)
        wl = _seed(db)
        wl_id = wl.id

        resp = client.delete(
            f'/api/v1/integrations/system/aderm/reconciliation/dead-letter/{wl_id}',
            headers=headers,
        )
        assert resp.status_code == 200, f"Expected 200, got {resp.status_code}: {resp.get_json()}"
        data = resp.get_json()
        assert data.get('discarded') is True

        # Record must be gone
        remaining = _db.session.get(WebhookDeliveryLog, wl_id)
        assert remaining is None, "Record still exists after discard — fix not applied"

    def test_second_delete_returns_404(self, client, admin_user, db):
        """After deletion, a second DELETE on the same ID returns 404."""
        headers = _admin_login(client, admin_user)
        wl = _seed(db)

        client.delete(
            f'/api/v1/integrations/system/aderm/reconciliation/dead-letter/{wl.id}',
            headers=headers,
        )
        resp2 = client.delete(
            f'/api/v1/integrations/system/aderm/reconciliation/dead-letter/{wl.id}',
            headers=headers,
        )
        assert resp2.status_code == 404

    def test_cannot_discard_non_dead_letter(self, client, admin_user, db):
        """A webhook that is not dead_letter must not be discardable (409)."""
        headers = _admin_login(client, admin_user)
        wl = _seed(db, status='failed')

        resp = client.delete(
            f'/api/v1/integrations/system/aderm/reconciliation/dead-letter/{wl.id}',
            headers=headers,
        )
        assert resp.status_code == 409
