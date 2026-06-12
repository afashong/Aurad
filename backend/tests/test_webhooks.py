"""Regression coverage for satellite webhook receivers."""
import hashlib
import hmac
import json
import time


def _signed_aderm_headers(body: bytes, secret: str) -> dict:
    timestamp = str(int(time.time()))
    signature = hmac.new(
        secret.encode('utf-8'),
        f'{timestamp}.'.encode('utf-8') + body,
        hashlib.sha256,
    ).hexdigest()
    return {
        'Content-Type': 'application/json',
        'X-ADERM-Timestamp': timestamp,
        'X-ADERM-Signature': f'sha256={signature}',
    }


def test_aderm_webhook_requires_signature(client):
    resp = client.post('/webhooks/aderm/document-approved', json={
        'auditId': 'audit-1',
        'documentId': 'doc-1',
        'documentName': 'evidence.pdf',
        'documentUrl': 'https://aderm.example.com/doc-1',
        'documentType': 'evidence',
        'mimeType': 'application/pdf',
        'fileSize': 42,
    })

    assert resp.status_code == 401


def test_prerat_webhook_requires_signature(client):
    resp = client.post('/webhooks/prerat/sync/assessment-1', json={'status': 'completed'})

    assert resp.status_code == 401


def test_aderm_webhook_rejects_invalid_signed_payload(client):
    secret = client.application.config.get('ADERM_WEBHOOK_SECRET', 'change-me-in-production')
    payload = {
        'auditId': 'audit-1',
        'documentId': 'doc-1',
        'documentName': 'evidence.pdf',
        'documentUrl': 'https://aderm.example.com/doc-1',
        'documentType': 'evidence',
        'mimeType': 'application/pdf',
        'fileSize': 42,
    }
    body = json.dumps(payload, separators=(',', ':')).encode()
    headers = _signed_aderm_headers(body + b'tampered', secret)

    resp = client.post('/webhooks/aderm/document-approved', data=body, headers=headers)

    assert resp.status_code == 401
