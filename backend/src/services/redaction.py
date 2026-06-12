"""Redaction helpers for logs and audit trails."""
from __future__ import annotations

import copy
import re
from collections.abc import Mapping, Sequence
from urllib.parse import urlsplit, urlunsplit

_REDACTED = '[REDACTED]'
_SECRET_KEY_RE = re.compile(
    r'(password|passwd|secret|token|api[_-]?key|authorization|cookie|set-cookie|jwt|private[_-]?key)',
    re.IGNORECASE,
)
_JWT_RE = re.compile(r'\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b')
_HEX_SECRET_RE = re.compile(r'\b[a-fA-F0-9]{48,}\b')
_BEARER_RE = re.compile(r'(?i)\bBearer\s+[A-Za-z0-9._~+/=-]{12,}')
_KEY_VALUE_RE = re.compile(
    r'(?i)\b(password|passwd|secret|token|api[_-]?key|jwt|private[_-]?key)=([^&\s]+)'
)


def _redact_url(value: str) -> str:
    try:
        parsed = urlsplit(value)
    except ValueError:
        return value
    if not parsed.scheme or not parsed.netloc or '@' not in parsed.netloc:
        return value
    host = parsed.hostname or ''
    if parsed.port:
        host = f'{host}:{parsed.port}'
    return urlunsplit((parsed.scheme, host, parsed.path, parsed.query, parsed.fragment))


def redact_text(value) -> str:
    text = str(value)
    text = _redact_url(text)
    text = _BEARER_RE.sub(f'Bearer {_REDACTED}', text)
    text = _JWT_RE.sub(_REDACTED, text)
    text = _HEX_SECRET_RE.sub(_REDACTED, text)
    text = _KEY_VALUE_RE.sub(lambda m: f'{m.group(1)}={_REDACTED}', text)
    return text


def redact_obj(value):
    """Return a redacted copy of common JSON-like values."""
    if value is None:
        return None
    if isinstance(value, Mapping):
        redacted = {}
        for key, item in value.items():
            key_str = str(key)
            redacted[key] = _REDACTED if _SECRET_KEY_RE.search(key_str) else redact_obj(item)
        return redacted
    if isinstance(value, (str, bytes)):
        return redact_text(value.decode('utf-8', errors='replace') if isinstance(value, bytes) else value)
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [redact_obj(item) for item in value]
    try:
        return copy.deepcopy(value)
    except Exception:
        return redact_text(value)
