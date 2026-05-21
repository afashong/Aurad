"""
Shared response helpers for AURA API endpoints.

Canonical response shapes
─────────────────────────
All AURA endpoints return one of three shapes:

1. Single resource (detail, create, update):
   {
     "<resource>": { ...fields... },      ← or flat fields at top level
     "status": "success"
   }

2. Paginated list:
   {
     "<resources>": [ ...items... ],
     "total":  150,
     "page":   1,
     "limit":  20,
     "status": "success"
   }

3. Error:
   {
     "error":   "Human-readable message",
     "details": { ... },                  ← optional, e.g. Marshmallow messages
     "status":  "error"
   }

Usage
─────
    from .responses import paginated, ok, error

    return paginated('audits', [a.to_dict() for a in audits], total, page, limit)
    return ok('audit', audit.to_dict())
    return error('Audit not found', status_code=404)

Why
───
The explore agent confirmed that all sampled endpoints return flat objects with
consistent pagination keys (total, page, limit), which is already close to the
standard above.  These helpers enforce the shape so future endpoints cannot
drift.  They also add the top-level 'status' field that was missing, making it
trivial for client middleware to detect errors without inspecting the HTTP status.
"""
from flask import jsonify
from typing import Any


def paginated(
    resource_key: str,
    items: list,
    total: int,
    page: int,
    limit: int,
    extra: dict | None = None,
    status_code: int = 200,
):
    """Return a paginated list response."""
    body: dict = {
        resource_key: items,
        'total': total,
        'page': page,
        'limit': limit,
        'status': 'success',
    }
    if extra:
        body.update(extra)
    return jsonify(body), status_code


def ok(data: dict | Any, status_code: int = 200):
    """
    Return a single-resource success response.

    If data is a dict it is merged directly into the envelope so existing
    flat-object shapes are preserved (no double-nesting).
    """
    if isinstance(data, dict):
        body = {**data, 'status': 'success'}
    else:
        body = {'data': data, 'status': 'success'}
    return jsonify(body), status_code


def created(data: dict | Any):
    """Shortcut for 201 Created."""
    return ok(data, status_code=201)


def error(message: str, details: dict | None = None, status_code: int = 400):
    """Return a structured error response."""
    body: dict = {'error': message, 'status': 'error'}
    if details is not None:
        body['details'] = details
    return jsonify(body), status_code
