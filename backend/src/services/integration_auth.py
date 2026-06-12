"""Shared headers for AURA-to-satellite service calls."""
from __future__ import annotations

from flask import current_app


def service_headers(*, content_type: bool = True, source: str = 'AURA') -> dict:
    headers = {}
    if content_type:
        headers['Content-Type'] = 'application/json'
    try:
        shared_secret = current_app.config.get('INTEGRATION_SHARED_SECRET', '')
    except RuntimeError:
        shared_secret = ''
    if shared_secret:
        headers['X-Integration-Secret'] = shared_secret
    headers['X-AURA-Source'] = source
    return headers
