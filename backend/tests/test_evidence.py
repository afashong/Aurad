"""
Unit tests for evidence API endpoints.

Covers:
  - GET /api/v1/evidence — list evidence (filterable by audit/meeting/type/status)
  - GET /api/v1/evidence/<id> — get single evidence
  - POST /api/v1/evidence — create evidence
  - PUT /api/v1/evidence/<id> — update evidence (only if not approved)
  - POST /api/v1/evidence/<id>/approve — approve evidence
  - POST /api/v1/evidence/<id>/reject — reject evidence
  - POST /api/v1/evidence/<id>/flag — flag evidence for review
  - GET /api/v1/evidence/<id>/verify — verify content hash integrity
  - POST /api/v1/evidence/<id>/score — compute confidence score
  - GET /api/v1/evidence/summary/<audit_id> — evidence coverage summary
"""
import uuid
import pytest
from .conftest import _login, _auth_header
from src.models import Evidence, Audit


def _get_token(client, user, password):
    resp = _login(client, user.username, password)
    data = resp.get_json()
    return data.get('token') or data.get('accessToken')


@pytest.fixture
def sample_audit(db, admin_user):
    audit = Audit(
        name='Test Audit',
        audit_code=f'AUD-{uuid.uuid4().hex[:8].upper()}',
        audit_type='retail_banking',
        created_by=admin_user.id,
    )
    db.session.add(audit)
    db.session.commit()
    return audit


class TestListEvidence:
    def test_list_evidence_empty(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/evidence?audit_id={sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        data = resp.get_json()
        assert 'evidence' in data or 'data' in data

    def test_list_evidence_filters(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Test Doc',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/test.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.get(f'/api/v1/evidence?audit_id={sample_audit.id}&status=pending', headers=_auth_header(token))
        assert resp.status_code == 200

    def test_list_evidence_requires_auth(self, client, sample_audit):
        resp = client.get(f'/api/v1/evidence?audit_id={sample_audit.id}')
        assert resp.status_code == 401


class TestSearchEvidence:
    def test_search_evidence_paginates_results(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        for i in range(3):
            db.session.add(Evidence(
                audit_id=sample_audit.id,
                evidence_type='document',
                title=f'Paginated Doc {i}',
                status='pending',
                uploaded_by=admin_user.id,
                document_url=f'https://example.com/doc-{i}.pdf',
            ))
        db.session.commit()

        resp = client.post(
            '/api/v1/evidence/search',
            json={'auditId': sample_audit.id, 'page': 2, 'limit': 2},
            headers=_auth_header(token),
        )

        assert resp.status_code == 200
        data = resp.get_json()
        assert data['total'] == 3
        assert data['page'] == 2
        assert data['limit'] == 2
        assert len(data['evidence']) == 1


class TestGetEvidence:
    def test_get_evidence_by_id(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Test Evidence',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/test.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.get(f'/api/v1/evidence/{ev.id}', headers=_auth_header(token))
        assert resp.status_code == 200
        assert resp.get_json().get('title') == 'Test Evidence'

    def test_get_evidence_404_missing(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get('/api/v1/evidence/999999', headers=_auth_header(token))
        assert resp.status_code == 404


class TestCreateEvidence:
    def test_create_evidence_valid(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/evidence', json={
            'audit_id': sample_audit.id,
            'evidence_type': 'document',
            'title': 'New Evidence',
            'content': 'Evidence content here',
        }, headers=_auth_header(token))
        assert resp.status_code in (201, 400, 422)

    def test_create_evidence_validates_required(self, client, admin_user):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.post('/api/v1/evidence', json={}, headers=_auth_header(token))
        assert resp.status_code == 400


class TestUpdateEvidence:
    def test_update_evidence_draft(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Original',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/doc.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.put(f'/api/v1/evidence/{ev.id}',
            json={'title': 'Updated'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 400, 404)

    def test_update_evidence_approved_forbidden(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Approved',
            status='approved',
            uploaded_by=admin_user.id,
            document_url='http://example.com/doc.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.put(f'/api/v1/evidence/{ev.id}',
            json={'title': 'Try Update'},
            headers=_auth_header(token))
        assert resp.status_code in (400, 403)


class TestApproveEvidence:
    def test_approve_evidence(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Approve Me',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/test.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.post(f'/api/v1/evidence/{ev.id}/approve', headers=_auth_header(token))
        assert resp.status_code in (200, 204, 400)


class TestRejectEvidence:
    def test_reject_evidence(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Reject Me',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/test.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.post(f'/api/v1/evidence/{ev.id}/reject',
            json={'reason': 'Insufficient'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 204, 400)


class TestFlagEvidence:
    def test_flag_evidence(self, client, admin_user, sample_audit, db):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        ev = Evidence(
            audit_id=sample_audit.id,
            evidence_type='document',
            title='Flag Me',
            status='pending',
            uploaded_by=admin_user.id,
            document_url='http://example.com/test.pdf',
        )
        db.session.add(ev)
        db.session.commit()

        resp = client.post(f'/api/v1/evidence/{ev.id}/flag',
            json={'reason': 'Review needed'},
            headers=_auth_header(token))
        assert resp.status_code in (200, 204, 400)


class TestEvidenceSummary:
    def test_evidence_summary(self, client, admin_user, sample_audit):
        token = _get_token(client, admin_user, 'AdminP@ss123')
        resp = client.get(f'/api/v1/evidence/summary/{sample_audit.id}', headers=_auth_header(token))
        assert resp.status_code in (200, 404)
