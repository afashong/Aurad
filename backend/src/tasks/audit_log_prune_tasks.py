"""
Celery task: prune old AuditAccessLog rows.

Runs nightly at 04:00 UTC. Deletes rows older than AUDIT_LOG_RETENTION_DAYS
(default 365) using a bulk DELETE against the indexed timestamp column so
the operation is a fast range scan rather than a row-by-row delete.
"""
import logging
from datetime import datetime, timedelta

from celery import shared_task
from flask import current_app
from sqlalchemy import text

from ..models import db

logger = logging.getLogger(__name__)


@shared_task(name='audit_log_prune_tasks.prune_audit_logs')
def prune_audit_logs():
    """
    Delete AuditAccessLog rows older than AUDIT_LOG_RETENTION_DAYS.

    Uses a raw DELETE with a parameterised cutoff so Postgres can use the
    existing timestamp index for a fast range scan. Logs the row count so
    ops staff can monitor table growth trends.
    """
    retention_days = current_app.config.get('AUDIT_LOG_RETENTION_DAYS', 365)
    cutoff = datetime.utcnow() - timedelta(days=retention_days)

    try:
        result = db.session.execute(
            text('DELETE FROM audit_access_logs WHERE timestamp < :cutoff'),
            {'cutoff': cutoff},
        )
        db.session.commit()
        deleted = result.rowcount
        logger.info(
            'audit_log_prune: deleted %d rows older than %s (%d-day retention)',
            deleted, cutoff.date(), retention_days,
        )
        return {'deleted': deleted, 'cutoff': cutoff.isoformat()}
    except Exception as exc:
        db.session.rollback()
        logger.error('audit_log_prune: failed — %s', exc)
        raise
