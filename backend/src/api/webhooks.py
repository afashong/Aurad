"""
Webhook receiver endpoints — registered at /webhooks/<app>/<event>.

These are thin aliases for the handlers that live in integrations.py.
Satellite apps (ADERM, PreRat) call AURA backend directly on port 5000
via host.docker.internal, so the path must NOT carry the /api/v1/integrations
prefix. Ground-truth URLs:

    POST /webhooks/aderm/document-approved
    POST /webhooks/aderm/document-rejected
    POST /webhooks/prerat/sync/<assessment_id>

All validation, HMAC verification, and business logic remain in integrations.py.
"""
from flask import Blueprint

from .integrations import (
    aderm_document_approved,
    aderm_document_rejected,
    prerat_sync,
)

webhooks_bp = Blueprint('webhooks', __name__)

webhooks_bp.add_url_rule(
    '/aderm/document-approved',
    'wh_aderm_document_approved',
    aderm_document_approved,
    methods=['POST'],
)
webhooks_bp.add_url_rule(
    '/aderm/document-rejected',
    'wh_aderm_document_rejected',
    aderm_document_rejected,
    methods=['POST'],
)
webhooks_bp.add_url_rule(
    '/prerat/sync/<string:assessment_id>',
    'wh_prerat_sync',
    prerat_sync,
    methods=['POST'],
)
