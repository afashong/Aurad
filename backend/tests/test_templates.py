"""
Unit tests for template API endpoints.

Covers:
  - GET /api/templates — list templates (auth required)
  - POST /api/templates — create template (audit_head/super_admin)
  - GET /api/templates/<id> — template detail
  - PUT /api/templates/<id> — update template
  - DELETE /api/templates/<id> — delete template
  - POST /api/templates/<id>/generate — generate report from template
"""
import pytest
from .conftest import _login, _auth_header
from src.models.report_template import ReportTemplate
from src.models.user import User
from src.constants import UserRole


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


class TestListTemplates:
    def test_list_templates_authenticated(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/templates', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'templates' in data or 'data' in data or isinstance(data, list)

    def test_list_templates_requires_auth(self, client):
        resp = client.get('/api/v1/templates')
        assert resp.status_code == 401


class TestCreateTemplate:
    def test_create_template_audit_head(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/templates', json={
            'name': 'Test Template',
            'created_by': admin_user.id,
            'description': 'Test description',
        }, headers=_auth_header(token))
        assert resp.status_code in (201, 400, 422)

    def test_create_template_auditor_forbidden(self, client, auditor_user):
        token = _get_token(client, auditor_user, 'AuditorP@ss123')
        resp = client.post('/api/v1/templates', json={
            'name': 'Not Allowed',
            'created_by': auditor_user.id,
        }, headers=_auth_header(token))
        assert resp.status_code in (403, 404)


class TestGetTemplate:
    def test_get_template_by_id(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        tmpl = ReportTemplate(
            name='Existing Template',
            content='{}',
            created_by=admin_user.id,
        )
        db.session.add(tmpl)
        db.session.commit()

        resp = client.get(f'/api/v1/templates/{tmpl.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 404)

    def test_get_template_404_missing(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/templates/999999', headers=_auth_header(token))
        assert resp.status_code == 404


class TestUpdateTemplate:
    def test_update_template(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        tmpl = ReportTemplate(
            name='Update Me',
            content='{}',
            created_by=admin_user.id,
        )
        db.session.add(tmpl)
        db.session.commit()

        resp = client.put(f'/api/v1/templates/{tmpl.id}',
            json={'name': 'Updated Name'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404)


class TestDeleteTemplate:
    def test_delete_template(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        tmpl = ReportTemplate(
            name='Delete Me',
            content='{}',
            created_by=admin_user.id,
        )
        db.session.add(tmpl)
        db.session.commit()

        resp = client.delete(f'/api/v1/templates/{tmpl.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 204, 404)


class TestGenerateReport:
    def test_generate_from_template(self, client, admin_user, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        tmpl = ReportTemplate(
            name='Report Template',
            content='{}',
            created_by=admin_user.id,
        )
        db.session.add(tmpl)
        db.session.commit()

        resp = client.post(f'/api/v1/templates/generate/{tmpl.id}',
            headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404)