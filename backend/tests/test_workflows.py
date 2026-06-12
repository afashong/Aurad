"""
Unit tests for Workflows API endpoints.

Covers:
  - POST /api/v1/workflows/run — start a workflow
  - GET /api/v1/workflows/status/<task_id> — get workflow status
  - GET /api/v1/workflows/list — list workflows
"""
import pytest
from .conftest import _get_token, _auth_header


class TestRunWorkflow:
    def test_run_requires_auth(self, client):
        resp = client.post('/api/v1/workflows/run', json={'type': 'test'})
        assert resp.status_code == 401

    def test_run_with_audit_head(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/workflows/run', json={
            'workflow_type': 'finding_generation',
            'audit_id': 1,
        }, headers=_auth_header(token))
        assert resp.status_code in (200, 201, 400, 404)

    def test_run_rejects_unowned_audit(self, client, db, admin_user, auditor_user):
        from src.models import Audit

        audit = Audit(
            name='Workflow Protected Audit',
            audit_code=f'WF-{__import__("uuid").uuid4().hex[:8].upper()}',
            audit_type='internal',
            created_by=admin_user.id,
            assigned_to=admin_user.id,
            department='IT',
        )
        db.session.add(audit)
        db.session.commit()

        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.post('/api/v1/workflows/run', json={
            'workflow_type': 'auto',
            'audit_id': audit.id,
            'payload': {'task_description': 'Run protected workflow'},
        }, headers=_auth_header(token))

        assert resp.status_code == 403


class TestWorkflowStatus:
    def test_status_requires_auth(self, client):
        resp = client.get('/api/v1/workflows/status/00000000-0000-0000-0000-000000000000')
        assert resp.status_code == 401

    def test_status_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/workflows/status/00000000-0000-0000-0000-000000000000',
            headers=_auth_header(token))
        assert resp.status_code in (200, 404)


class TestListWorkflows:
    def test_list_requires_auth(self, client):
        resp = client.get('/api/v1/workflows/list')
        assert resp.status_code == 401

    def test_list_with_auth(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/workflows/list', headers=_auth_header(token))
        assert resp.status_code == 200
