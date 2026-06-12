"""
Shared API utility helpers.

safe_int   — parse query/path integers without raising ValueError (C4)
api_error  — log exception detail server-side, return a generic message to the
             client so internal stack traces and SQL never reach HTTP responses (S5)
"""
import logging

_log = logging.getLogger(__name__)


def safe_int(value, default: int, min_val: int = None, max_val: int = None) -> int:
    """
    Parse *value* as an integer, returning *default* on any conversion error.
    Optionally clamp the result to [min_val, max_val].

    Fixes: C4 — bare int() in query-param parsing raises ValueError on non-numeric input.
    """
    try:
        result = int(value)
    except (TypeError, ValueError):
        return default
    if min_val is not None:
        result = max(min_val, result)
    if max_val is not None:
        result = min(max_val, result)
    return result


def api_error(exc: Exception, public_msg: str, status: int = 500) -> tuple[dict, int]:
    """
    Log the full exception server-side and return a safe public error dict.

    Usage:
        except Exception as e:
            return jsonify(api_error(e, 'Failed to create evidence')[0]), 500

    Fixes: S5 — raw str(e) in responses leaks LDAP bind strings, SQL column
    names, and internal service URLs to HTTP clients.
    """
    _log.exception(public_msg)
    return {'error': public_msg}, status


def invalidate_compliance_score_cache() -> None:
    """Best-effort invalidation for cached compliance score responses."""
    try:
        from flask import current_app
        import redis

        url = current_app.config.get('CACHE_REDIS_URL', 'redis://localhost:6379/2')
        client = redis.Redis.from_url(url, decode_responses=True, socket_timeout=1)
        for key in client.scan_iter('compliance_score:*', count=100):
            client.delete(key)
    except Exception:
        _log.debug('Compliance score cache invalidation skipped', exc_info=True)
