"""Focused tests for shared audit access policy."""
from datetime import datetime

from src.api.access import can_access_audit
from src.constants import UserRole
from src.models.audit import Audit
from src.models.user import User


def test_audit_access_denies_deleted_audit(admin_user):
    audit = Audit(deleted_at=datetime.utcnow())

    assert can_access_audit(admin_user, audit) is False


def test_audit_access_scopes_auditor_to_assignment_or_creator(admin_user, auditor_user):
    other_audit = Audit(assigned_to=admin_user.id, created_by=admin_user.id, department='IT')
    assigned_audit = Audit(assigned_to=auditor_user.id, created_by=admin_user.id, department='IT')
    created_audit = Audit(assigned_to=admin_user.id, created_by=auditor_user.id, department='IT')

    assert can_access_audit(auditor_user, other_audit) is False
    assert can_access_audit(auditor_user, assigned_audit) is True
    assert can_access_audit(auditor_user, created_audit) is True


def test_audit_access_scopes_audit_head_to_department():
    head = User(role=UserRole.AUDIT_HEAD, department='Internal Audit')
    same_department = Audit(department='Internal Audit')
    other_department = Audit(department='Finance')

    assert can_access_audit(head, same_department) is True
    assert can_access_audit(head, other_department) is False
