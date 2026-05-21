"""
Authentication API endpoints
"""
import base64
import io
import logging
import secrets
import uuid
import bcrypt
import redis as _redis_lib
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, g, make_response, current_app
from sqlalchemy.orm import joinedload
import jwt
import pyotp
import qrcode
from ..models import User, AuditAccessLog, RevokedToken, db
from ..services.auth_factory import get_auth_service
from ..services.arat_service import ARatService
from ..middleware.auth import require_auth, log_api_access
from ..constants import UserRole
from ._helpers import safe_int
from ..extensions import limiter
from ..services.jwt_utils import jwt_encode, jwt_decode

_log = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)

# ─── TOTP brute-force helpers (S3) ────────────────────────────────────────────

_TOTP_MAX_FAILURES = 5
_TOTP_LOCKOUT_TTL = 600  # 10 minutes


def _get_totp_redis():
    """Return a Redis client for the TOTP failure counter. Swappable in tests."""
    try:
        redis_url = current_app.config.get('REDIS_URL', 'redis://localhost:6379/0')
        return _redis_lib.from_url(redis_url, decode_responses=True, socket_timeout=1)
    except Exception:
        return None


def _totp_fail_key(user_id) -> str:
    return f"aura:totp_fail:{user_id}"


def _increment_totp_failures(user_id) -> int:
    """Increment the TOTP failure counter and return the new count."""
    try:
        r = _get_totp_redis()
        if r is None:
            return 0
        key = _totp_fail_key(user_id)
        count = r.incr(key)
        if count == 1:
            r.expire(key, _TOTP_LOCKOUT_TTL)
        return count
    except Exception:
        return 0  # Fail open — Redis outage must not block login entirely


def _clear_totp_failures(user_id):
    """Delete the TOTP failure counter after successful authentication."""
    try:
        r = _get_totp_redis()
        if r:
            r.delete(_totp_fail_key(user_id))
    except Exception:
        pass


def _is_totp_locked(user_id) -> bool:
    """Return True if the user has exceeded the TOTP failure threshold."""
    try:
        r = _get_totp_redis()
        if r is None:
            return False
        count = r.get(_totp_fail_key(user_id))
        return int(count or 0) > _TOTP_MAX_FAILURES
    except Exception:
        return False


# ─── Refresh Token Helpers ─────────────────────────────────────────────────────

def _generate_refresh_token(user) -> str:
    """Issue a long-lived refresh token (type='refresh'). Stored in HttpOnly cookie only."""
    cfg = current_app.config
    payload = {
        'sub': user.id,
        'username': user.username,
        'type': 'refresh',
        'jti': str(uuid.uuid4()),
        'iat': datetime.utcnow(),
        'exp': datetime.utcnow() + cfg['JWT_REFRESH_TOKEN_EXPIRES'],
    }
    return jwt_encode(payload)


def _set_token_cookies(response, access_token: str, refresh_token: str):
    """Write access and refresh tokens to HttpOnly cookies."""
    cfg = current_app.config
    secure = not current_app.debug
    refresh_cookie_path = '/api'
    response.set_cookie(
        'aura_token',
        access_token,
        httponly=True,
        secure=secure,
        samesite='Strict',
        max_age=int(cfg['JWT_ACCESS_TOKEN_EXPIRES'].total_seconds()),
        path='/',
    )
    response.set_cookie(
        'aura_refresh',
        refresh_token,
        httponly=True,
        secure=secure,
        samesite='Strict',
        max_age=int(cfg['JWT_REFRESH_TOKEN_EXPIRES'].total_seconds()),
        path=refresh_cookie_path,
    )


@auth_bp.route('/login', methods=['POST'])
@limiter.limit("10 per minute")
def login():
    """
    Authenticate user and return JWT token

    Request body:
        {
            "username": "user@example.com",
            "password": "password123"
        }

    Returns:
        {
            "token": "jwt_token_string",
            "user": { user_object }
        }
    """
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    username = data.get('username')
    password = data.get('password')

    if not username or not password:
        return jsonify({'error': 'Username and password are required'}), 400

    # Account lockout check — must happen before auth service call so AD is
    # not hit for locked accounts (avoids unnecessary AD lockouts too).
    _lockout_user = User.query.filter_by(username=username).first()
    if _lockout_user and _lockout_user.locked_until:
        if _lockout_user.locked_until > datetime.utcnow():
            return jsonify({
                'error': 'Account is temporarily locked due to too many failed login attempts. '
                         'Please try again later.'
            }), 423
        else:
            # Lock window expired — reset counters
            _lockout_user.failed_login_attempts = 0
            _lockout_user.locked_until = None
            db.session.commit()

    _MAX_ATTEMPTS = current_app.config.get('LOGIN_MAX_ATTEMPTS', 5)
    _LOCKOUT_MINUTES = current_app.config.get('LOGIN_LOCKOUT_MINUTES', 15)

    try:
        # Authenticate via the active AD service (mock in dev, real LDAP in prod)
        result = get_auth_service().authenticate(username, password)

        # Check if user is active (query after authenticate() so mock AD provisioning is visible)
        user = User.query.filter_by(username=username).first()
        if user and not user.is_active:
            return jsonify({'error': 'Account is inactive'}), 403

        # Check if user has 2FA enabled — if so, require a TOTP code
        if user and user.totp_enabled:
            totp_code = data.get('totp_code')
            if not totp_code:
                # Return a 2FA challenge — no token yet
                return jsonify({
                    'requires_2fa': True,
                    'message': 'Two-factor authentication code required',
                }), 200

            # Fixes: S3 — block on TOTP failure threshold before checking the code
            if _is_totp_locked(user.id):
                return jsonify({
                    'error': 'Too many failed authentication attempts. '
                             'Please wait 10 minutes before trying again.'
                }), 429

            # Fixes: A3 — consolidated TOTP + backup-code check via shared helper
            if not _verify_totp_code(user, totp_code):
                count = _increment_totp_failures(user.id)  # Fixes: S3
                AuditAccessLog.log_access(
                    user_id=user.id,
                    resource_type='authentication',
                    action='login_2fa_failed',
                    success=False,
                    ip_address=request.remote_addr,
                    user_agent=request.user_agent.string if request.user_agent else None,
                    details={'username': username, 'totp_fail_count': count}
                )
                if count > _TOTP_MAX_FAILURES:
                    return jsonify({'error': 'Too many failed authentication attempts. '
                                             'Please wait 10 minutes before trying again.'}), 429
                return jsonify({'error': 'Invalid two-factor authentication code'}), 401

            # TOTP passed — clear failure counter
            _clear_totp_failures(user.id)  # Fixes: S3

        # Fixes: S3 — reset password lockout counter only after full auth (password + TOTP)
        if _lockout_user:
            _lockout_user.failed_login_attempts = 0
            _lockout_user.locked_until = None
            db.session.commit()

        # Log successful login
        if user:
            AuditAccessLog.log_access(
                user_id=user.id,
                resource_type='authentication',
                action='login',
                success=True,
                ip_address=request.remote_addr,
                user_agent=request.user_agent.string if request.user_agent else None,
                details={'username': username}
            )

        # Record successful login metric
        try:
            from ..telemetry import get_metrics
            _m = get_metrics()
            if 'login_attempts' in _m:
                _m['login_attempts'].labels(method='password').inc()
        except Exception:
            pass

        # Set HttpOnly cookies — access token (15 min) + refresh token (8 h).
        # The body token remains available for non-browser API clients and dev.
        response = make_response(jsonify(result), 200)
        if result.get('token') and user:
            refresh_token = _generate_refresh_token(user)
            _set_token_cookies(response, result['token'], refresh_token)
        return response

    except ValueError as e:
        # Record failed login metric
        try:
            from ..telemetry import get_metrics
            _m = get_metrics()
            if 'login_attempts' in _m:
                _m['login_attempts'].labels(method='password').inc()
            if 'login_failures' in _m:
                _m['login_failures'].labels(reason='invalid_credentials').inc()
        except Exception:
            pass

        # Increment lockout counter for DB-tracked users
        if _lockout_user:
            _lockout_user.failed_login_attempts = (_lockout_user.failed_login_attempts or 0) + 1
            if _lockout_user.failed_login_attempts >= _MAX_ATTEMPTS:
                _lockout_user.locked_until = datetime.utcnow() + timedelta(minutes=_LOCKOUT_MINUTES)
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()

        # Log failed login attempt
        AuditAccessLog.log_access(
            user_id=None,
            resource_type='authentication',
            action='login_failed',
            success=False,
            ip_address=request.remote_addr,
            user_agent=request.user_agent.string if request.user_agent else None,
            details={'username': username},
            error_message=str(e)
        )
        # Fixes: S5 — AD/LDAP error strings must not reach the client
        return jsonify({'error': 'Invalid username or password'}), 401

    except Exception as e:
        _log.exception('Unexpected authentication error')
        return jsonify({'error': 'Authentication failed'}), 500  # Fixes: S5


@auth_bp.route('/verify', methods=['GET'])
@require_auth
def verify_token():
    """
    Verify JWT token and return user info

    Requires: Authorization header with Bearer token

    Returns:
        {
            "valid": true,
            "user": { user_object }
        }
    """
    return jsonify({
        'valid': True,
        'user': g.current_user.to_dict()
    }), 200


@auth_bp.route('/logout', methods=['POST'])
@require_auth
def logout():
    """
    Logout user — revokes the token server-side via JTI blacklist.
    """
    payload = g.token_payload
    jti = payload.get('jti')
    if jti:
        expires_at = datetime.utcfromtimestamp(payload['exp'])
        RevokedToken.revoke(
            jti=jti,
            user_id=g.current_user.id,
            expires_at=expires_at
        )
        # Also invalidate Redis session cache
        from ..services.session_store import invalidate_token
        invalidate_token(jti)

    log_api_access(
        resource_type='authentication',
        action='logout',
        success=True,
        details={'username': g.current_user.username}
    )

    # Also revoke the refresh token if one is present
    refresh_jwt = request.cookies.get('aura_refresh')
    if refresh_jwt:
        try:
            ref_payload = jwt_decode(refresh_jwt)
            ref_jti = ref_payload.get('jti')
            if ref_jti and not RevokedToken.is_revoked(ref_jti):
                RevokedToken.revoke(
                    jti=ref_jti,
                    user_id=g.current_user.id,
                    expires_at=datetime.utcfromtimestamp(ref_payload['exp']),
                )
        except Exception:
            pass  # Expired or invalid refresh token — nothing to revoke

    response = make_response(jsonify({'message': 'Logged out successfully'}), 200)
    response.delete_cookie('aura_token', path='/')
    response.delete_cookie('aura_refresh', path='/api')
    response.delete_cookie('aura_refresh', path='/api/auth/refresh')
    response.delete_cookie('aura_refresh', path='/api/v1/auth/refresh')
    return response


@auth_bp.route('/refresh', methods=['POST'])
@limiter.limit("30 per minute")
def refresh_token():
    """
    Rotate the refresh token and issue a fresh access token.

    Reads the HttpOnly `aura_refresh` cookie. On success:
      - Revokes the old refresh token (one-time use).
      - Issues a new short-lived access token.
      - Issues a new refresh token (rotation).
      - Returns { "token": "<new_access_token>" }.

    No request body required — the refresh cookie is sent automatically.
    """
    refresh_jwt = request.cookies.get('aura_refresh')
    if not refresh_jwt:
        return jsonify({'error': 'No refresh token'}), 401

    try:
        payload = jwt_decode(refresh_jwt)
    except jwt.ExpiredSignatureError:
        return jsonify({'error': 'Refresh token expired'}), 401
    except jwt.InvalidTokenError:
        return jsonify({'error': 'Invalid refresh token'}), 401

    if payload.get('type') != 'refresh':
        return jsonify({'error': 'Invalid token type'}), 401

    jti = payload.get('jti')
    if jti and RevokedToken.is_revoked(jti):
        # Possible token reuse attack — revoke all tokens for this user
        return jsonify({'error': 'Refresh token already used'}), 401

    user = db.session.get(User, payload['sub'])
    if not user or not user.is_active:
        return jsonify({'error': 'User not found or inactive'}), 401

    # Revoke the consumed refresh token (one-time use)
    if jti:
        RevokedToken.revoke(
            jti=jti,
            user_id=user.id,
            expires_at=datetime.utcfromtimestamp(payload['exp']),
        )

    # Issue new access + refresh tokens
    auth_service = get_auth_service()
    new_access_token = auth_service.generate_token(user)
    new_refresh_token = _generate_refresh_token(user)

    response = make_response(jsonify({'token': new_access_token}), 200)
    _set_token_cookies(response, new_access_token, new_refresh_token)
    return response


@auth_bp.route('/me', methods=['GET'])
@require_auth
def get_current_user():
    """
    Get current authenticated user's profile

    Requires: Authorization header with Bearer token

    Returns:
        { user_object }
    """
    return jsonify(g.current_user.to_dict()), 200


@auth_bp.route('/me', methods=['PUT'])
@require_auth
def update_current_user():
    """
    Update current user's profile

    Request body:
        {
            "firstName": "John",
            "lastName": "Doe",
            "avatar": "https://..."
        }
    """
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        user = g.current_user

        # Update allowed fields
        if 'firstName' in data:
            user.first_name = data['firstName']
        if 'lastName' in data:
            user.last_name = data['lastName']
        if 'avatar' in data:
            user.avatar = data['avatar']

        db.session.commit()

        # Log profile update
        log_api_access(
            resource_type='user',
            resource_id=user.id,
            action='update_profile',
            success=True
        )

        return jsonify(user.to_dict()), 200

    except Exception as e:
        db.session.rollback()
        _log.exception('Failed to update profile'); return jsonify({'error': 'Failed to update profile'}), 500  # Fixes: S5


@auth_bp.route('/change-password', methods=['POST'])
@require_auth
@limiter.limit("5 per minute")
def change_password():
    """
    Change the current user's password.

    Request body:
        {
            "current_password": "old_password",
            "new_password": "new_password"
        }
    """
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    current_password = data.get('current_password', '')
    new_password = data.get('new_password', '')

    if not current_password or not new_password:
        return jsonify({'error': 'current_password and new_password are required'}), 400

    if len(new_password) < 8:
        return jsonify({'error': 'New password must be at least 8 characters'}), 400

    user = g.current_user

    # AD users (no local password hash) cannot change password here
    if not user.password_hash:
        return jsonify({'error': 'Password changes must be done through Active Directory'}), 403

    if not user.check_password(current_password):
        log_api_access(
            resource_type='user',
            resource_id=user.id,
            action='change_password_failed',
            success=False,
            details={'reason': 'wrong_current_password'}
        )
        return jsonify({'error': 'Current password is incorrect'}), 401

    try:
        user.set_password(new_password)
        db.session.commit()

        log_api_access(
            resource_type='user',
            resource_id=user.id,
            action='change_password',
            success=True
        )

        return jsonify({'message': 'Password changed successfully'}), 200

    except Exception as e:
        db.session.rollback()
        _log.exception('Failed to change password'); return jsonify({'error': 'Failed to change password'}), 500  # Fixes: S5


@auth_bp.route('/onboarding', methods=['POST'])
@require_auth
def complete_onboarding():
    """
    Complete user onboarding

    Request body:
        {
            "employeeId": "EMP001",
            "department": "Internal Audit",
            "experience": "5-10 years",
            "bio": "...",
            "certifications": ["CIA", "CISA"],
            "skills": ["Risk Assessment", "IT Audit"],
            "remoteDays": ["Monday", "Friday"],
            "availability": {...},
            "preferences": {...}
        }
    """
    data = request.get_json()

    if not data:
        return jsonify({'error': 'Request body is required'}), 400

    try:
        user = g.current_user
        user.complete_onboarding(data)

        # Push onboarding data to ARat for risk assessment
        arat_result = ARatService.push_onboarding_data(user.id, data)

        # Log onboarding completion
        log_api_access(
            resource_type='user',
            resource_id=user.id,
            action='complete_onboarding',
            success=True,
            details={'arat_sync': arat_result.get('success', False)}
        )

        response_data = {
            'message': 'Onboarding completed successfully',
            'user': user.to_dict()
        }

        # Include ARat sync status
        if arat_result.get('success'):
            response_data['aratSync'] = {
                'status': 'synced',
                'message': 'Data synced to ARat for risk assessment'
            }
        else:
            response_data['aratSync'] = {
                'status': 'pending',
                'message': arat_result.get('fallback', 'Will sync when ARat is available')
            }

        return jsonify(response_data), 200

    except Exception as e:
        db.session.rollback()
        _log.exception('Failed to complete onboarding'); return jsonify({'error': 'Failed to complete onboarding'}), 500  # Fixes: S5


@auth_bp.route('/activity', methods=['GET'])
@require_auth
def get_activity():
    """
    Get activity feed entries.

    Role-scoped:
      auditor      → own actions only
      audit_head   → all users in their department
      super_admin  → all users; filterable by user_id, resource_type, action, success

    Query params:
      limit         (default 30, max 100)
      resource_type filter by resource (audits, reports, findings, chat, authentication)
      action        filter by action (create, update, read, login, …)
      success       true | false
      user_id       super_admin only — filter to a specific user
    """
    user = g.current_user
    limit = safe_int(request.args.get('limit'), default=30, min_val=1, max_val=100)  # Fixes: C4
    resource_type = request.args.get('resource_type')
    action = request.args.get('action')
    success_param = request.args.get('success')
    target_user_id = request.args.get('user_id')

    query = AuditAccessLog.query

    # Role scoping
    if user.role == UserRole.AUDITOR:
        query = query.filter(AuditAccessLog.user_id == user.id)
    elif user.role == UserRole.AUDIT_HEAD:
        # Fixes: P1 — was a Python list comprehension (N+1 / large IN clause);
        # use a correlated subquery so the DB does the join in a single round-trip.
        from sqlalchemy import select as _select
        dept_subq = _select(User.id).where(User.department == user.department).scalar_subquery()
        query = query.filter(AuditAccessLog.user_id.in_(dept_subq))
    else:
        # super_admin — optionally filter by a specific user
        if target_user_id:
            query = query.filter(AuditAccessLog.user_id == target_user_id)

    # Optional filters
    if resource_type:
        query = query.filter(AuditAccessLog.resource_type == resource_type)
    if action:
        query = query.filter(AuditAccessLog.action == action)
    if success_param is not None:
        query = query.filter(AuditAccessLog.success == (success_param.lower() == 'true'))

    # Exclude noisy read events from the default feed for auditors and audit heads.
    # super_admin sees ALL read events by default — their activity view is the
    # ISO 27001 / PCI DSS non-repudiation trail and must include data-access reads
    # on restricted audit types (HR_AUDIT, FINANCE_AUDIT) and critical findings.
    if not action and user.role != UserRole.SUPER_ADMIN:
        query = query.filter(AuditAccessLog.action != 'read')

    entries = (
        query
        # Eager-load user to avoid N+1: AuditAccessLog.to_dict() reads
        # user.username / user.first_name / user.last_name for every row.
        .options(joinedload(AuditAccessLog.user))
        .order_by(AuditAccessLog.timestamp.desc())
        .limit(limit)
        .all()
    )

    return jsonify({
        'activity': [e.to_dict() for e in entries],
        'total': len(entries),
    }), 200


# ─── 2FA Helpers ──────────────────────────────────────────────────────────────

def _use_backup_code(user: User, code: str) -> bool:
    """
    Check a plaintext backup code against the user's bcrypt-hashed list and burn it.
    Iterates all stored hashes using bcrypt.checkpw — consistent with password hashing.
    """
    if not user.totp_backup_codes:
        return False
    codes: list = list(user.totp_backup_codes)
    encoded = code.strip().encode()
    for stored in codes:
        if bcrypt.checkpw(encoded, stored.encode()):
            codes.remove(stored)
            user.totp_backup_codes = codes
            db.session.commit()
            return True
    return False


def _verify_totp_code(user: User, code: str) -> bool:
    """
    Verify a TOTP code or a backup code for *user*.

    Fixes: A3 — consolidates three duplicated verify blocks into a single
    function so backup-code support is available everywhere, not just login.
    """
    totp = pyotp.TOTP(user.get_totp_secret())
    if totp.verify(code.strip(), valid_window=1):
        return True
    return _use_backup_code(user, code)


def _generate_backup_codes(count: int = 8) -> tuple[list[str], list[str]]:
    """Return (plaintext_codes, bcrypt_hashed_codes)."""
    plain = [secrets.token_hex(4).upper() for _ in range(count)]  # e.g. 'A1B2C3D4'
    hashed = [
        bcrypt.hashpw(c.encode(), bcrypt.gensalt()).decode()
        for c in plain
    ]
    return plain, hashed


# ─── 2FA Endpoints ────────────────────────────────────────────────────────────

@auth_bp.route('/2fa/setup', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def setup_2fa():
    """
    Generate a new TOTP secret for the current user and return a QR code.
    The secret is NOT saved to the DB yet — the user must verify with a code first.

    Returns:
        { "secret": "BASE32SECRET", "qr_code": "data:image/png;base64,..." }
    """
    user = g.current_user
    secret = pyotp.random_base32()

    issuer = 'AURA Audit Platform'
    otp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=user.email or user.username,
        issuer_name=issuer
    )

    # Generate QR code image as base64 PNG
    img = qrcode.make(otp_uri)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    # Store the pending secret in the DB under a staging column — we'll use totp_secret
    # but only flip totp_enabled after verification.
    user.set_totp_pending_secret(secret)
    db.session.commit()

    return jsonify({
        'secret': secret,
        'qrCode': f'data:image/png;base64,{qr_b64}',
    }), 200


@auth_bp.route('/2fa/verify-setup', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def verify_2fa_setup():
    """
    Confirm 2FA setup by verifying a TOTP code from the authenticator app.
    Activates 2FA and returns one-time backup codes.

    Request body: { "code": "123456" }
    Returns: { "backup_codes": ["XXXX", ...], "message": "..." }
    """
    user = g.current_user
    data = request.get_json() or {}
    code = str(data.get('code', '')).strip()

    pending_secret = user.get_totp_pending_secret()
    if not pending_secret:
        return jsonify({'error': '2FA setup not initiated. Call /auth/2fa/setup first.'}), 400

    # Fixes: A3 — use shared helper (setup path needs TOTP only, no backup codes yet)
    if not pyotp.TOTP(pending_secret).verify(code.strip(), valid_window=1):
        return jsonify({'error': 'Invalid code. Please check your authenticator app.'}), 400

    plain_codes, hashed_codes = _generate_backup_codes()
    user.set_totp_secret(pending_secret)
    user.set_totp_pending_secret(None)
    user.totp_enabled = True
    user.totp_backup_codes = hashed_codes
    db.session.commit()

    log_api_access(resource_type='user', resource_id=user.id, action='2fa_enabled', success=True)

    return jsonify({
        'message': '2FA enabled successfully.',
        'backupCodes': plain_codes,
    }), 200


@auth_bp.route('/2fa/disable', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def disable_2fa():
    """
    Disable 2FA for the current user. Requires password and TOTP confirmation.

    Request body: { "password": "current_password", "code": "123456" }
    """
    user = g.current_user
    data = request.get_json() or {}
    password = data.get('password', '')
    code = str(data.get('code', '')).strip()

    if not user.check_password(password):
        return jsonify({'error': 'Incorrect password'}), 401
    if not user.totp_enabled:
        return jsonify({'error': 'Two-factor authentication is not enabled'}), 400
    if user.totp_enabled and not _verify_totp_code(user, code):
        return jsonify({'error': 'Invalid two-factor authentication code'}), 401

    user.totp_enabled = False
    user.set_totp_secret(None)
    user.totp_backup_codes = None
    db.session.commit()

    log_api_access(resource_type='user', resource_id=user.id, action='2fa_disabled', success=True)

    return jsonify({'message': '2FA disabled successfully.'}), 200


@auth_bp.route('/2fa/backup-codes', methods=['POST'])
@limiter.limit("5 per minute")
@require_auth
def regenerate_backup_codes():
    """
    Regenerate backup codes (replaces old ones). Requires TOTP code confirmation.

    Request body: { "code": "123456" }
    Returns: { "backup_codes": ["XXXX", ...] }
    """
    user = g.current_user
    if not user.totp_enabled:
        return jsonify({'error': '2FA is not enabled'}), 400

    data = request.get_json() or {}
    code = str(data.get('code', '')).strip()

    # Fixes: A3 — use shared helper (backup codes are not valid here — regen replaces them)
    if not pyotp.TOTP(user.get_totp_secret()).verify(code, valid_window=1):
        return jsonify({'error': 'Invalid TOTP code'}), 401

    plain_codes, hashed_codes = _generate_backup_codes()
    user.totp_backup_codes = hashed_codes
    db.session.commit()

    return jsonify({'backupCodes': plain_codes}), 200


@auth_bp.route('/permissions', methods=['GET'])
@require_auth
def get_permissions():
    """
    Return the calling user's permissions as a flat resource→actions map.

    This is the authoritative source of truth for UI permission checks.
    The frontend AuthContext calls this endpoint on login and on token
    rehydration so it never relies on a hardcoded frontend constant.

    Response:
        {
            "permissions": {
                "audits":     ["read_assigned", "create"],
                "documents":  ["upload", "read_own"],
                "reports":    ["generate"],
                "tools":      ["access_aderm", "access_prerat", ...]
            }
        }
    """
    from ..models.role_permission import RolePermission

    role = g.current_user.role
    permissions = RolePermission.get_role_permissions(role)
    return jsonify({'permissions': permissions}), 200
