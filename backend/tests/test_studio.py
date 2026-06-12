"""Regression coverage for the internal Skills & Agents Studio API."""
import io

from .conftest import _get_token, _auth_header


def test_studio_agents_requires_auth(client):
    resp = client.get('/api/v1/studio/agents')

    assert resp.status_code == 401


def test_studio_upload_forbids_plain_auditor(client, auditor_user):
    token = _get_token(client, auditor_user, 'AuditorP@ss123')

    resp = client.post(
        '/api/v1/studio/agents/upload',
        data={'file': (io.BytesIO(b'id: demo\nname: Demo\n'), 'agent.yml')},
        content_type='multipart/form-data',
        headers=_auth_header(token),
    )

    assert resp.status_code == 403


def test_studio_upload_admin_gets_validation_response(client, admin_user):
    token = _get_token(client, admin_user, 'AdminP@ss123')

    resp = client.post('/api/v1/studio/agents/upload', headers=_auth_header(token))

    assert resp.status_code == 400
    assert 'file' in resp.get_json()['error']
