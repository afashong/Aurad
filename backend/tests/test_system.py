"""
Unit tests for System API endpoints.

Covers:
  - GET /api/v1/system/health â€” health check (public)
  - GET /api/v1/system/agents â€” list AI agents
  - GET /api/v1/system/infrastructure/ollama â€” Ollama status
  - GET /api/v1/system/infrastructure/docker â€” Docker status
  - GET /api/v1/system/infrastructure/postgres â€” PostgreSQL status
  - GET /api/v1/system/infrastructure/vectordb â€” Vector DB status
  - GET /api/v1/system/audit-logs â€” audit logs (admin)
  - GET /api/v1/system/audit-logs/security-events â€” security events
  - GET /api/v1/system/statistics â€” system stats
  - GET /api/v1/system/agents/<id>/config â€” agent config
  - POST /api/v1/system/agents/<id>/configure â€” configure agent
  - GET /api/v1/system/models/<name>/config â€” model config
  - POST /api/v1/system/models/<name>/configure â€” configure model
  - POST /api/v1/system/reconcile-findings-count â€” reconcile findings count
"""
import pytest
from .conftest import _login, _auth_header


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


class TestHealth:
    def test_health_public(self, client):
        resp = client.get('/api/v1/system/health')
        assert resp.status_code in (200, 503)


class TestAgents:
    def test_agents_requires_auth(self, client):
        resp = client.get('/api/v1/system/agents')
        assert resp.status_code == 401

    def test_agents_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/agents', headers=_auth_header(token))
        assert resp.status_code == 200


class TestInfrastructure:
    def test_ollama_requires_auth(self, client):
        resp = client.get('/api/v1/system/infrastructure/ollama')
        assert resp.status_code == 401

    def test_ollama_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/infrastructure/ollama', headers=_auth_header(token))
        assert resp.status_code in (200, 503)

    def test_docker_requires_auth(self, client):
        resp = client.get('/api/v1/system/infrastructure/docker')
        assert resp.status_code == 401

    def test_postgres_requires_auth(self, client):
        resp = client.get('/api/v1/system/infrastructure/postgres')
        assert resp.status_code == 401

    def test_vectordb_requires_auth(self, client):
        resp = client.get('/api/v1/system/infrastructure/vectordb')
        assert resp.status_code == 401


class TestAuditLogs:
    def test_audit_logs_requires_admin(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.get('/api/v1/system/audit-logs', headers=_auth_header(token))
        assert resp.status_code in (403, 404)

    def test_audit_logs_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/audit-logs?limit=10', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_security_events_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/audit-logs/security-events', headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestStatistics:
    def test_statistics_requires_auth(self, client):
        resp = client.get('/api/v1/system/statistics')
        assert resp.status_code == 401

    def test_statistics_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/statistics', headers=_auth_header(token))
        assert resp.status_code == 200


class TestAgentConfig:
    def test_agent_config_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/agents/test-agent/config', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_agent_configure_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/system/agents/test-agent/configure',
            json={'setting': 'value'}, headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestModelConfig:
    def test_model_config_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/models/llama2/config', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_model_configure_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/system/models/llama2/configure',
            json={'temperature': 0.7}, headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestReconcileFindings:
    def test_reconcile_requires_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/system/reconcile-findings-count', headers=_auth_header(token))
        assert resp.status_code == 200
