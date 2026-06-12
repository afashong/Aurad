"""
Authentication and Authorization Middleware

Flask request-context contract
───────────────────────────────
After any of the three auth decorators (require_auth, require_role,
require_permission) succeeds, the following are guaranteed to be set
on Flask's request-scoped g object:

    g.current_user  : User   — the authenticated SQLAlchemy User ORM instance
    g.token_payload : dict   — the decoded JWT payload (sub, jti, exp, role, …)

Route handlers must access user properties via attribute access (g.current_user.role,
g.current_user.id), never via dict-style access (g.current_user.get('role')).
"""
from functools import wraps
from flask import request, jsonify, g
import jwt
import logging

from ..models import User, RolePermission, AuditAccessLog, RevokedToken, db
from ..services.auth_factory import get_auth_service

logger = logging.getLogger(__name__)


def decode_token(token: str) -> dict:
    """
    Decode and verify a raw JWT token string.
    Returns the payload dict. Raises jwt.InvalidTokenError on failure.
    Used by WebSocket handlers that cannot use the request decorator.
    """
    from ..services.jwt_utils import jwt_decode
    payload = jwt_decode(token)
    if payload.get('type', 'access') != 'access':
        raise jwt.InvalidTokenError('Invalid token type')
    return payload


def get_token_from_request():
    """
    Extract JWT token from the request.
    Checks HttpOnly cookie first (preferred, XSS-safe), then falls back
    to the Authorization header (API clients / dev without HTTPS).
    """
    # 1. HttpOnly cookie (production path)
    cookie_token = request.cookies.get('aura_token')
    if cookie_token:
        return cookie_token

    # 2. Authorization header fallback (API clients / dev)
    auth_header = request.headers.get('Authorization', '')
    if not auth_header:
        return None

    parts = auth_header.split()
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return None

    return parts[1]


def _authenticate_request():
    """
    Shared authentication core used by all three auth decorators.

    On success: populates g.current_user and g.token_payload, returns None.
    On failure: returns a (Response, status_code) tuple ready to be returned
                by the calling decorator.

    Centralising here means any security patch (token-type validation,
    additional blacklist checks, etc.) is applied uniformly to require_auth,
    require_role, and require_permission in one edit.
    """
    from ..services.session_store import get_cached_token, invalidate_token
    
    token = get_token_from_request()

    if not token:
        log_unauthorized_access('missing_token', 'unknown')
        return jsonify({'error': 'Missing authentication token'}), 401

    try:
        # Fixes: S4 — token fragments must never appear in logs at any level
        auth_service = get_auth_service()
        payload = auth_service.verify_token(token)

        if payload.get('type', 'access') != 'access':
            log_unauthorized_access('invalid_token_type', payload.get('username'))
            return jsonify({'error': 'Invalid token type'}), 401

        # Check token blacklist
        jti = payload.get('jti')
        if jti and RevokedToken.is_revoked(jti):
            return jsonify({'error': 'Token has been revoked'}), 401

        # Try Redis session cache first (avoids DB hit)
        if jti:
            cached = get_cached_token(jti)
            if cached:
                # Use cached user data instead of DB query
                user = db.session.get(User, cached.get('user_id'))
                if user and user.is_active:
                    g.current_user = user
                    g.token_payload = payload
                    return None  # success from cache

        # Load user from DB (fallback or cache miss)
        user = db.session.get(User, payload['sub'])
        if not user:
            log_unauthorized_access('user_not_found', payload.get('username'))
            return jsonify({'error': 'User not found'}), 401

        if not user.is_active:
            log_unauthorized_access('inactive_user', user.username)
            return jsonify({'error': 'User account is inactive'}), 403

        # Cache the token validation result in Redis
        if jti and user:
            from ..services.session_store import cache_token
            # role is stored as a string, not enum
            role_str = user.role.value if hasattr(user.role, 'value') else user.role
            cache_token(jti, user.id, user.username, role_str, int(payload.get('exp', 0)))

        g.current_user = user
        g.token_payload = payload
        return None  # success

    except jwt.ExpiredSignatureError:
        log_unauthorized_access('expired_token', 'unknown')
        return jsonify({'error': 'Token has expired'}), 401
    except jwt.InvalidTokenError:
        log_unauthorized_access('invalid_token', 'unknown')
        return jsonify({'error': 'Invalid token'}), 401
    except Exception:
        logger.exception('Authentication error')
        log_unauthorized_access('auth_error', 'unknown')
        return jsonify({'error': 'Authentication failed'}), 401


def require_auth(f):
    """
    Decorator to require authentication.

    Usage:
        @require_auth
        def my_endpoint():
            # Access current user via g.current_user
            pass
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        error = _authenticate_request()
        if error is not None:
            return error
        return f(*args, **kwargs)

    return decorated_function


def require_role(allowed_roles):
    """
    Decorator to enforce role-based access control.

    Args:
        allowed_roles: List of role strings that can access the endpoint

    Usage:
        @require_role([UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN])
        def approve_report():
            pass
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            error = _authenticate_request()
            if error is not None:
                return error

            if g.current_user.role not in allowed_roles:
                log_unauthorized_access('insufficient_role', g.current_user.username, {
                    'required_roles': allowed_roles,
                    'user_role': g.current_user.role
                })
                return jsonify({'error': 'Insufficient permissions'}), 403

            return f(*args, **kwargs)

        return decorated_function
    return decorator


def require_permission(resource, action):
    """
    Decorator to enforce granular permission checking.

    Args:
        resource: Resource type (e.g., 'audits', 'reports', 'users')
        action: Action type (e.g., 'read', 'create', 'approve')

    Usage:
        @require_permission('audits', 'access_hr')
        def get_hr_audits():
            pass
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            error = _authenticate_request()
            if error is not None:
                return error

            has_permission = RolePermission.has_permission(g.current_user.role, resource, action)
            if not has_permission:
                log_unauthorized_access('permission_denied', g.current_user.username, {
                    'resource': resource,
                    'action': action,
                    'user_role': g.current_user.role
                })
                return jsonify({'error': 'Permission denied'}), 403

            return f(*args, **kwargs)

        return decorated_function
    return decorator


def log_unauthorized_access(reason, username, details=None):
    """Log unauthorized access attempts"""
    try:
        user = None
        if username and username != 'unknown':
            user = User.query.filter_by(username=username).first()

        if user:
            AuditAccessLog.log_access(
                user_id=user.id,
                resource_type='authentication',
                action='unauthorized_access',
                success=False,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string if request.user_agent else None,
                details={'reason': reason, **(details or {})},
                error_message=f'Unauthorized access attempt: {reason}'
            )
    except Exception as e:
        print(f"Failed to log unauthorized access: {e}")


def log_api_access(resource_type, action, resource_id=None, success=True, details=None, raise_on_error=False):
    """Helper to log API access from authenticated endpoints"""
    try:
        if hasattr(g, 'current_user') and g.current_user:
            AuditAccessLog.log_access(
                user_id=g.current_user.id,
                resource_type=resource_type,
                resource_id=resource_id,
                action=action,
                success=success,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string if request.user_agent else None,
                details=details
            )
    except Exception as e:
        if raise_on_error:
            raise
        print(f"Failed to log API access: {e}")
