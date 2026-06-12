"""
Unit tests for Learning/Analytics API endpoints.

Covers:
  - GET  /api/v1/learning/insights/<audit_id> — get audit insights
  - POST /api/v1/learning/push/prerat/<audit_id> — push to PreRat
  - POST /api/v1/learning/push/arat/<audit_id> — push to ARat
  - POST /api/v1/learning/push/all/<audit_id> — push to all systems
  - POST /api/v1/learning/auto-sync/<audit_id> — auto-sync learning
  - GET  /api/v1/learning/analytics/trends — analytics trends
  - GET  /api/v1/learning/analytics/recurring-risks — recurring risks
  - GET  /api/v1/learning/analytics/top-risks — top risks
  - GET  /api/v1/learning/analytics/recommendations — recommendations
  - GET  /api/v1/learning/analytics/impact — impact analytics
"""
import uuid
import pytest
from .conftest import _get_token, _auth_header
from src.models import Audit


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Learning Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='internal',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestLearningInsights:
    def test_insights_requires_auth(self, client, sample_audit):
        resp = client.get(f'/api/v1/learning/insights/{sample_audit.id}')
        assert resp.status_code == 401

    def test_insights_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/learning/insights/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_auditor_cannot_read_unassigned_audit_insights(self, client, db, admin_user, auditor_user):
        audit = Audit(
            name='Other Audit',
            audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
            audit_type='internal',
            created_by=admin_user.id,
            assigned_to=admin_user.id,
            department='IT',
            status='completed',
        )
        db.session.add(audit)
        db.session.commit()

        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get(f'/api/v1/learning/insights/{audit.id}', headers=_auth_header(token))
        assert resp.status_code == 403


class TestLearningPush:
    def test_push_prerat_requires_auth(self, client, sample_audit):
        resp = client.post(f'/api/v1/learning/push/prerat/{sample_audit.id}')
        assert resp.status_code == 401

    def test_push_prerat_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/learning/push/prerat/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404)

    def test_push_arat_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/learning/push/arat/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404)

    def test_push_all_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/learning/push/all/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404)

    def test_auditor_cannot_push_unassigned_audit(self, client, db, admin_user, auditor_user):
        audit = Audit(
            name='Other Push Audit',
            audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
            audit_type='internal',
            created_by=admin_user.id,
            assigned_to=admin_user.id,
            department='IT',
            status='completed',
        )
        db.session.add(audit)
        db.session.commit()

        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.post(f'/api/v1/learning/push/prerat/{audit.id}', headers=_auth_header(token))
        assert resp.status_code == 403


class TestLearningAutoSync:
    def test_auto_sync_requires_auth(self, client, sample_audit):
        resp = client.post(f'/api/v1/learning/auto-sync/{sample_audit.id}')
        assert resp.status_code == 401

    def test_auto_sync_with_auth(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post(f'/api/v1/learning/auto-sync/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404)


class TestLearningAnalytics:
    def test_analytics_trends_requires_auth(self, client):
        resp = client.get('/api/v1/learning/analytics/trends')
        assert resp.status_code == 401

    def test_analytics_trends_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/learning/analytics/trends', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_analytics_recurring_risks_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/learning/analytics/recurring-risks', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_analytics_top_risks_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/learning/analytics/top-risks', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_analytics_recommendations_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/learning/analytics/recommendations', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_analytics_impact_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/learning/analytics/impact', headers=_auth_header(token))
        assert resp.status_code in (200, 404)
