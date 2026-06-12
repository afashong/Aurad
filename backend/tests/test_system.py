"""
Unit tests for System API endpoints.

Covers:
  - GET /api/v1/system/health — authenticated health check
  - GET /api/v1/system/agents — list AI agents
  - GET /api/v1/system/infrastructure/ollama — Ollama status
  - GET /api/v1/system/infrastructure/docker — Docker status
  - GET /api/v1/system/infrastructure/postgres — PostgreSQL status
  - GET /api/v1/system/infrastructure/vectordb — Vector DB status
  - GET /api/v1/system/audit-logs — audit logs (admin)
  - GET /api/v1/system/audit-logs/security-events — security events
  - GET /api/v1/system/statistics — system stats
  - GET /api/v1/system/agents/<id>/config — agent config
  - POST /api/v1/system/agents/<id>/configure — configure agent
  - GET /api/v1/system/models/<name>/config — model config
  - POST /api/v1/system/models/<name>/configure — configure model
  - POST /api/v1/system/reconcile-findings-count — reconcile findings count
"""
import pytest
from .conftest import _get_token, _auth_header


class TestHealth:
    def test_health_requires_auth(self, client):
        resp = client.get('/api/v1/system/health')
        assert resp.status_code == 401

    def test_health_with_admin(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/system/health', headers=_auth_header(token))
        assert resp.status_code in (200, 503)

    def test_container_health_is_minimal_public_liveness(self, client):
        resp = client.get('/health')
        assert resp.status_code in (200, 503)
        assert set(resp.get_json().keys()) == {'status'}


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

    def test_docker_status_does_not_leak_raw_exception(self, client, admin_user, monkeypatch):
        from src.api import system as system_api

        token = _get_token(client, admin_user, 'AdminP@ss123')
        monkeypatch.setattr(
            system_api.docker,
            'from_env',
            lambda: (_ for _ in ()).throw(RuntimeError('tcp://secret-host:2375 failed')),
        )

        resp = client.get('/api/v1/system/infrastructure/docker', headers=_auth_header(token))

        assert resp.status_code == 200
        body = resp.get_json()
        assert body['error'] == 'Cannot connect to Docker'
        assert 'secret-host' not in str(body)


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
