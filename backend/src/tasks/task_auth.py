"""
Dispatch-time task authorization helpers.

Long-running Celery tasks may sit in the queue for minutes before a worker
picks them up. By embedding the user's ID and role at dispatch time and
re-checking authorization when the task *starts*, we catch role changes and
account deactivations that happen while the task is waiting.

Usage in a task:
    from .task_auth import check_task_user

    @celery.task(bind=True, ...)
    def my_task(self, ..., dispatched_by: str = None, dispatched_role: str = None):
        user = check_task_user(dispatched_by, dispatched_role, allowed_roles=['audit_head', 'super_admin'])
        if user is None:
            return {'error': 'dispatch user no longer authorized', 'status': 'aborted'}
        ...
"""
import logging
from typing import Optional

logger = logging.getLogger(__name__)


def check_task_user(
    user_id: Optional[str],
    dispatched_role: Optional[str] = None,
    allowed_roles: Optional[list] = None,
):
    """
    Verify the dispatching user is still active (and optionally in allowed_roles).

    Returns the User object on success, or None if the check fails.
    Designed to be called at the very start of a Celery task body, inside a
    Flask application context (Celery tasks created with make_celery have one).

    Args:
        user_id:        The user.id passed at dispatch time.
        dispatched_role: The role the user held at dispatch (for audit logging).
        allowed_roles:  If provided, the current DB role must be in this list.
    """
    if not user_id:
        return None  # Anonymous or system-initiated task — no user to validate

    try:
        from ..models import User, db
        user = db.session.get(User, user_id)

        if not user:
            logger.warning(
                'Task aborted — dispatching user %s no longer exists', user_id
            )
            return None

        if not user.is_active:
            logger.warning(
                'Task aborted — dispatching user %s account is inactive', user.username
            )
            return None

        if allowed_roles and user.role not in allowed_roles:
            logger.warning(
                'Task aborted — user %s role changed from %s to %s; '
                'required one of %s',
                user.username, dispatched_role, user.role, allowed_roles,
            )
            return None

        return user

    except Exception as exc:
        logger.error('check_task_user failed for user_id=%s: %s', user_id, exc)
        return None
