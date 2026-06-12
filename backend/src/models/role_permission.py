import uuid
import logging
from datetime import datetime, timedelta
from typing import Optional
from flask import current_app
import redis
from . import db

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Authoritative permission matrix
#
# This is the single source of truth for what permissions must exist in the
# role_permissions table.  seed_default_permissions() and
# assert_permissions_complete() both derive from this constant so they can
# never drift apart.
#
# Format: (role, resource, action)
# ---------------------------------------------------------------------------
REQUIRED_PERMISSIONS: frozenset[tuple[str, str, str]] = frozenset({
    # ── Auditor ──────────────────────────────────────────────────────────────
    ('auditor', 'audits',    'read_assigned'),
    ('auditor', 'audits',    'create'),
    ('auditor', 'documents', 'upload'),
    ('auditor', 'documents', 'read_own'),
    ('auditor', 'reports',   'generate'),
    ('auditor', 'tools',     'access_aderm'),
    ('auditor', 'tools',     'access_prerat'),
    ('auditor', 'tools',     'access_arat'),
    ('auditor', 'tools',     'access_policy_library'),
    # ── Audit Head ───────────────────────────────────────────────────────────
    ('audit_head', 'audits',    'read_assigned'),
    ('audit_head', 'audits',    'create'),
    ('audit_head', 'audits',    'read_all'),
    ('audit_head', 'audits',    'access_hr'),
    ('audit_head', 'audits',    'access_finance'),
    ('audit_head', 'audits',    'assign'),
    ('audit_head', 'audits',    'read_sensitive'),
    ('audit_head', 'documents', 'upload'),
    ('audit_head', 'documents', 'read_own'),
    ('audit_head', 'documents', 'read_all'),
    ('audit_head', 'reports',   'generate'),
    ('audit_head', 'reports',   'approve'),
    ('audit_head', 'analytics', 'view_team'),
    ('audit_head', 'tools',     'access_aderm'),
    ('audit_head', 'tools',     'access_prerat'),
    ('audit_head', 'tools',     'access_arat'),
    ('audit_head', 'tools',     'access_policy_library'),
    # ── Super Admin ──────────────────────────────────────────────────────────
    ('super_admin', 'audits',          'read_assigned'),
    ('super_admin', 'audits',          'create'),
    ('super_admin', 'audits',          'read_all'),
    ('super_admin', 'audits',          'access_hr'),
    ('super_admin', 'audits',          'access_finance'),
    ('super_admin', 'audits',          'assign'),
    ('super_admin', 'audits',          'read_sensitive'),
    ('super_admin', 'documents',       'upload'),
    ('super_admin', 'documents',       'read_own'),
    ('super_admin', 'documents',       'read_all'),
    ('super_admin', 'reports',         'generate'),
    ('super_admin', 'reports',         'approve'),
    ('super_admin', 'analytics',       'view_team'),
    ('super_admin', 'analytics',       'view_system'),
    ('super_admin', 'system',          'configure'),
    ('super_admin', 'system',          'monitor'),
    ('super_admin', 'users',           'manage'),
    ('super_admin', 'users',           'create'),
    ('super_admin', 'users',           'delete'),
    ('super_admin', 'infrastructure',  'monitor'),
    ('super_admin', 'infrastructure',  'configure'),
    ('super_admin', 'tools',           'access_aderm'),
    ('super_admin', 'tools',           'access_prerat'),
    ('super_admin', 'tools',           'access_arat'),
    ('super_admin', 'tools',           'access_policy_library'),
})

# ---------------------------------------------------------------------------
# Module-level permission cache
#
# The role_permissions table is seeded once at startup and almost never
# changes. Querying it on every authenticated API call is wasteful.
#
# The cache is a frozenset of (role, resource, action) tuples, loaded once
# per process and refreshed automatically after CACHE_TTL seconds.
# Call invalidate_permission_cache() after any write to role_permissions.
# ---------------------------------------------------------------------------

CACHE_TTL = timedelta(hours=1)

_permission_cache: Optional[frozenset] = None
_cache_loaded_at: Optional[datetime] = None
_cache_version: Optional[str] = None
_CACHE_VERSION_KEY = 'aura:permission_cache:version'


def _load_permission_cache() -> frozenset:
    """Load all role_permissions rows into a frozenset of (role,resource,action) tuples."""
    rows = db.session.execute(
        db.select(
            RolePermission.role,
            RolePermission.resource,
            RolePermission.action,
        )
    ).all()
    cache = frozenset((r.role, r.resource, r.action) for r in rows)
    logger.debug('Permission cache loaded: %d entries', len(cache))
    return cache


def _redis_client():
    try:
        url = current_app.config.get('CACHE_REDIS_URL', 'redis://localhost:6379/2')
        return redis.Redis.from_url(url, decode_responses=True, socket_timeout=1)
    except Exception:
        return None


def _get_shared_cache_version() -> Optional[str]:
    client = _redis_client()
    if not client:
        return None
    try:
        version = client.get(_CACHE_VERSION_KEY)
        if version is None:
            version = str(int(datetime.utcnow().timestamp()))
            client.set(_CACHE_VERSION_KEY, version)
        return version
    except Exception:
        logger.warning('Permission cache version check failed; using local cache only')
        return None


def _get_cache() -> frozenset:
    """Return the cache, refreshing it if absent or stale."""
    global _permission_cache, _cache_loaded_at, _cache_version
    now = datetime.utcnow()
    shared_version = _get_shared_cache_version()
    version_changed = shared_version is not None and shared_version != _cache_version
    if (
        _permission_cache is None
        or _cache_loaded_at is None
        or version_changed
        or (now - _cache_loaded_at) > CACHE_TTL
    ):
        _permission_cache = _load_permission_cache()
        _cache_loaded_at = now
        _cache_version = shared_version
    return _permission_cache


def invalidate_permission_cache():
    """
    Force the cache to reload on the next request.
    Call this whenever role_permissions rows are inserted or deleted.
    """
    global _permission_cache, _cache_loaded_at, _cache_version
    _permission_cache = None
    _cache_loaded_at = None
    _cache_version = None
    client = _redis_client()
    if client:
        try:
            client.incr(_CACHE_VERSION_KEY)
        except Exception:
            logger.warning('Failed to publish permission cache invalidation')
    logger.debug('Permission cache invalidated')


class RolePermission(db.Model):
    """Role-based permissions matrix"""

    __tablename__ = 'role_permissions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    role = db.Column(db.String(50), nullable=False, index=True)
    resource = db.Column(db.String(100), nullable=False, index=True)
    action = db.Column(db.String(50), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('role', 'resource', 'action', name='uq_role_resource_action'),
    )

    def __repr__(self):
        return f'<RolePermission {self.role}:{self.resource}:{self.action}>'

    def to_dict(self):
        return {
            'id': self.id,
            'role': self.role,
            'resource': self.resource,
            'action': self.action,
        }

    @staticmethod
    def has_permission(role: str, resource: str, action: str) -> bool:
        """
        Check if a role has permission for a resource/action.

        Uses the module-level cache — no DB query on cache hit.
        Cache auto-refreshes after CACHE_TTL (1 hour) or when
        invalidate_permission_cache() is called after a write.
        """
        try:
            return (role, resource, action) in _get_cache()
        except Exception:
            # Cache load failed (e.g. DB not yet available during testing).
            # Fall back to a direct DB query so the request still works.
            logger.warning('Permission cache unavailable, falling back to DB query')
            return RolePermission.query.filter_by(
                role=role, resource=resource, action=action
            ).first() is not None

    @staticmethod
    def get_role_permissions(role):
        """Get all permissions for a role (grouped by resource)."""
        result: dict[str, list[str]] = {}
        for (r, res, act) in _get_cache():
            if r != role:
                continue
            result.setdefault(res, []).append(act)
        return result

    @staticmethod
    def seed_default_permissions():
        """Insert any missing rows from REQUIRED_PERMISSIONS into the DB."""
        added = 0
        for role, resource, action in REQUIRED_PERMISSIONS:
            exists = RolePermission.query.filter_by(
                role=role, resource=resource, action=action
            ).first()
            if not exists:
                db.session.add(RolePermission(role=role, resource=resource, action=action))
                added += 1

        db.session.commit()
        invalidate_permission_cache()
        print(f"Default permissions seeded: {added} row(s) added, "
              f"{len(REQUIRED_PERMISSIONS) - added} already present.")

    @staticmethod
    def assert_permissions_complete() -> list[tuple[str, str, str]]:
        """
        Verify every row in REQUIRED_PERMISSIONS exists in the DB.

        Returns the list of missing (role, resource, action) tuples so the
        caller can decide how to handle them.  Also logs each missing entry
        at ERROR level so it surfaces in alerting pipelines.

        Typical usage in create_app():

            missing = RolePermission.assert_permissions_complete()
            if missing and app.config['FLASK_ENV'] == 'production':
                raise RuntimeError(...)
        """
        existing = _get_cache()
        missing = sorted(REQUIRED_PERMISSIONS - existing)
        for role, resource, action in missing:
            logger.error(
                'Permission matrix gap: (%s, %s, %s) is absent from role_permissions. '
                'Run `flask init-db` or call RolePermission.seed_default_permissions() '
                'to repair.',
                role, resource, action,
            )
        return missing
