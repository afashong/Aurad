from .conftest import _auth_header, _get_token


def _token_for(user):
    from src.services.mock_ad_service import MockADService
    return MockADService.generate_token(user)


def test_documentation_requires_auth(client):
    resp = client.get('/api/v1/documentation')
    assert resp.status_code == 401


def test_users_can_read_seeded_aura_guide(client, admin_user):
    token = _get_token(client, admin_user, 'AdminP@ss123')

    resp = client.get('/api/v1/documentation', headers=_auth_header(token))

    assert resp.status_code == 200
    data = resp.get_json()
    assert data['total'] >= 1
    assert any(page['slug'] == 'how-to-use-aura' for page in data['pages'])

    detail = client.get('/api/v1/documentation/how-to-use-aura', headers=_auth_header(token))
    assert detail.status_code == 200
    page = detail.get_json()['page']
    assert 'How to use AURA' in page['title']
    assert 'ADERM' in page['content']


def test_auditor_cannot_create_documentation(client, auditor_user):
    token = _get_token(client, auditor_user, 'AuditorP@ss123')

    resp = client.post(
        '/api/v1/documentation',
        headers=_auth_header(token),
        json={'title': 'Auditor guide', 'content': 'Nope'},
    )

    assert resp.status_code == 403


def test_admin_can_create_update_and_delete_documentation(client, admin_user):
    token = _get_token(client, admin_user, 'AdminP@ss123')
    headers = _auth_header(token)

    created = client.post(
        '/api/v1/documentation',
        headers=headers,
        json={
            'title': 'Using AURA meetings',
            'summary': 'Meeting workflow guide',
            'category': 'Meetings',
            'content': '# Meetings\n\nRecord minutes and approvals.',
            'displayOrder': 5,
        },
    )
    assert created.status_code == 201
    page = created.get_json()['page']
    assert page['slug'] == 'using-aura-meetings'

    updated = client.patch(
        '/api/v1/documentation/using-aura-meetings',
        headers=headers,
        json={'content': '# Meetings\n\nUpdated admin content.', 'isPublished': False},
    )
    assert updated.status_code == 200
    assert updated.get_json()['page']['isPublished'] is False

    deleted = client.delete('/api/v1/documentation/using-aura-meetings', headers=headers)
    assert deleted.status_code == 200

    missing = client.get('/api/v1/documentation/using-aura-meetings', headers=headers)
    assert missing.status_code == 404


def test_unpublished_documentation_hidden_from_non_admin(client, db, admin_user, auditor_user):
    admin_token = _token_for(admin_user)
    auditor_token = _token_for(auditor_user)

    created = client.post(
        '/api/v1/documentation',
        headers=_auth_header(admin_token),
        json={
            'title': 'Admin draft',
            'content': 'Draft only',
            'isPublished': False,
        },
    )
    assert created.status_code == 201

    auditor_resp = client.get('/api/v1/documentation/admin-draft', headers=_auth_header(auditor_token))
    assert auditor_resp.status_code == 404

    admin_resp = client.get('/api/v1/documentation/admin-draft', headers=_auth_header(admin_token))
    assert admin_resp.status_code == 200
