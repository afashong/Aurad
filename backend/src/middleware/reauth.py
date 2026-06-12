"""
Re-authentication middleware for sensitive operations.

Requires users to confirm their password within the last N minutes
before performing sensitive actions like:
- Deleting users
- Changing roles
- Approving reports
- Disabling 2FA
- Changing other users' passwords
"""
import time
from functools import wraps
from flask import request, jsonify, g, current_app
import redis


# Development/test fallback only. Production stores re-auth state in Redis so
# Gunicorn workers share the same sensitive-operation gate.
_reauth_timestamps = {}


def _get_reauth_timeout() -> int:
    """Get re-auth timeout in seconds from config."""
    return current_app.config.get('REAUTH_TIMEOUT_SECONDS', 300)  # Default 5 minutes


def _reauth_key(user_id: int) -> str:
    return f'aura:reauth:{user_id}'


def _redis_client():
    redis_url = current_app.config.get('SESSION_REDIS_URL', 'redis://localhost:6379/3')
    return redis.from_url(redis_url, decode_responses=True, socket_timeout=1)


def _use_redis_reauth() -> bool:
    return current_app.config.get(
        'REAUTH_USE_REDIS',
        current_app.config.get('FLASK_ENV') == 'production',
    )


def _is_recently_authenticated(user_id: int) -> bool:
    """Check if user has authenticated within the timeout period."""
    if _use_redis_reauth():
        try:
            return _redis_client().exists(_reauth_key(user_id)) == 1
        except redis.RedisError:
            if current_app.config.get('FLASK_ENV') == 'production':
                return False

    timestamp = _reauth_timestamps.get(user_id, 0)
    elapsed = time.time() - timestamp
    return elapsed < _get_reauth_timeout()


def mark_reauth(user_id: int):
    """Mark that user has recently re-authenticated."""
    if _use_redis_reauth():
        try:
            _redis_client().setex(_reauth_key(user_id), _get_reauth_timeout(), '1')
            return
        except redis.RedisError:
            if current_app.config.get('FLASK_ENV') == 'production':
                raise

    _reauth_timestamps[user_id] = time.time()


def require_reauth(f):
    """
    Decorator to require re-authentication for sensitive endpoints.
    
    Usage:
        @require_reauth()
        def delete_user(user_id):
            ...
    
    The actual password verification should happen in the endpoint
    by calling verify_reauth_password() before the sensitive operation.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # Check if user is authenticated first
        if not hasattr(g, 'current_user') or not g.current_user:
            return jsonify({'error': 'Authentication required'}), 401
        
        # Check if user has recently re-authenticated
        if not _is_recently_authenticated(g.current_user.id):
            return jsonify({
                'error': 'Re-authentication required for this operation',
                'code': 'REAUTH_REQUIRED',
                'message': 'Please confirm your password to continue'
            }), 403
        
        return f(*args, **kwargs)
    return decorated


def verify_reauth_password(user, password: str) -> bool:
    """
    Verify user's password for re-authentication.
    
    Returns True if password is correct, False otherwise.
    On success, marks the user as recently authenticated.
    """
    from ..models import User
    
    if not user.check_password(password):
        return False
    
    # Mark as authenticated
    mark_reauth(user.id)
    return True


class ReauthRequired(Exception):
    """Exception raised when re-authentication is required."""
    def __init__(self, message="Re-authentication required"):
        self.message = message
        super().__init__(self.message)


def check_reauth(user_id: int) -> None:
    """Raise ReauthRequired if user hasn't recently re-authenticated."""
    if not _is_recently_authenticated(user_id):
        raise ReauthRequired()
