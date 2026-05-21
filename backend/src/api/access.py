"""Shared resource-level authorization helpers for API routes."""
from flask import jsonify

from ..constants import UserRole


def can_access_audit(user, audit) -> bool:
    """Return True when user is allowed to access an audit record."""
    if not user or not audit or getattr(audit, 'deleted_at', None):
        return False
    if user.role == UserRole.SUPER_ADMIN:
        return True
    if user.role == UserRole.AUDIT_HEAD:
        return audit.department == user.department
    if user.role == UserRole.AUDITOR:
        return audit.assigned_to == user.id or audit.created_by == user.id
    return False


def audit_access_denied():
    return jsonify({'error': 'You do not have access to this audit'}), 403
