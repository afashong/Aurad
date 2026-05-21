"""
Shared Flask extensions — instantiated here, init_app()'d in create_app().
This avoids circular imports between the app factory and blueprints.
"""
import threading
from celery import Celery
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_socketio import SocketIO

# Thread-local storage for the current correlation ID.
# Set in Flask before_request (and echoed to here so Celery's before_task_publish
# signal can pick it up from the same thread).  Set again in task_prerun on the
# worker side so that worker log records carry the originating request ID.
correlation_id_ctx = threading.local()

def _jwt_or_ip_key() -> str:
    """
    Rate-limit key function.

    Authenticated requests are keyed by JWT subject (user ID) so that a single
    misbehaving user behind a corporate NAT cannot exhaust the limit for all
    colleagues sharing the same IP.

    Unauthenticated requests (login, token-less calls) fall back to the remote IP.

    The JWT is decoded WITHOUT signature verification — we only need the sub claim
    for keying, not for authentication.  The route handler still verifies the full
    token; this lookup cannot be used to bypass auth.
    """
    from flask import request as _req
    auth = _req.headers.get('Authorization', '')
    if auth.startswith('Bearer '):
        try:
            import jwt as _jwt
            payload = _jwt.decode(
                auth[7:], options={'verify_signature': False}, algorithms=['HS256']
            )
            sub = payload.get('sub')
            if sub:
                return f'user:{sub}'
        except Exception:
            pass
    return get_remote_address()


# Rate limiter — reads storage from RATELIMIT_STORAGE_URI in Flask app config
# (set to REDIS_URL in Config so limits are shared across all gunicorn workers).
# Falls back to in-memory only if the app config key is absent (e.g. bare pytest).
limiter = Limiter(
    key_func=_jwt_or_ip_key,
    default_limits=[],
)

# Bare Celery instance — configured by make_celery(app) in celery_app.py.
# Tasks import this directly; broker/backend are set at app startup.
celery = Celery()

socketio = SocketIO()
