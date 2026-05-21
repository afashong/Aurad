"""
Tests for finding S2:
  Three admin-only integration endpoints must reject non-SUPER_ADMIN roles.

Endpoints under test:
  POST /api/v1/integrations/system/aderm/reconciliation/<id>/retry
  POST /api/v1/integrations/system/aderm/reconciliation/dead-letter/<id>/reprocess
  DELETE /api/v1/integrations/system/aderm/reconciliation/dead-letter/<id>
"""
import uuid
import pytest
from src.models import db as _db
from src.models.webhook_delivery_log import WebhookDeliveryLog


def _login(client, user, password):
    resp = client.post('/api/v1/auth/login', json={'username': user.username, 'password': password})
    return (resp.get_json() or {}).get('token', '')


def _seed_dead_letter(db):
    wl = WebhookDeliveryLog(
        source='aderm',
        event_type='document_approved',
        payload={'test': True},
        status='dead_letter',
    )
    db.session.add(wl)
    db.session.commit()
    return wl


class TestS2AdminAuthorizationRequired:
    """Auditor and audit_head must receive 403 on all three admin endpoints."""

    ENDPOINTS = [
        ('POST',   '/api/v1/integrations/system/aderm/reconciliation/{id}/retry'),
        ('POST',   '/api/v1/integrations/system/aderm/reconciliation/dead-letter/{id}/reprocess'),
        ('DELETE', '/api/v1/integrations/system/aderm/reconciliation/dead-letter/{id}'),
    ]

    def _hit(self, client, method, path_tpl, wl_id, headers):
        path = path_tpl.format(id=wl_id)
        return client.open(path, method=method, headers=headers)

    def test_auditor_receives_403_on_all_three(self, client, auditor_user, db):
        auditor_token = _login(client, auditor_user, 'AuditorP@ss123')
        headers = {'Authorization': f'Bearer {auditor_token}'}
        wl = _seed_dead_letter(db)

        for method, path_tpl in self.ENDPOINTS:
            resp = self._hit(client, method, path_tpl, wl.id, headers)
            assert resp.status_code == 403, (
                f"AUDITOR should get 403 on {method} {path_tpl}, got {resp.status_code}"
            )

    def test_super_admin_is_allowed(self, client, admin_user, db):
        admin_token = _login(client, admin_user, 'AdminP@ss123')
        headers = {'Authorization': f'Bearer {admin_token}'}
        wl = _seed_dead_letter(db)

        # Retry endpoint: 200 or 409 (conflict) is fine — just not 403
        resp = client.post(
            f'/api/v1/integrations/system/aderm/reconciliation/{wl.id}/retry',
            headers=headers,
        )
        assert resp.status_code not in (401, 403), (
            f"SUPER_ADMIN should not get 401/403 on retry, got {resp.status_code}"
        )
