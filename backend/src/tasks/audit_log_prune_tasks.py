"""Celery task: monitor old AuditAccessLog rows.

AuditAccessLog is append-only and protected from UPDATE/DELETE in production.
This task reports rows older than AUDIT_LOG_RETENTION_DAYS so operations can
export/archive via an approved WORM or partition-retention process.
"""
import logging
from datetime import datetime, timedelta

from celery import shared_task
from flask import current_app

from ..models.audit_access_log import AuditAccessLog

logger = logging.getLogger(__name__)


@shared_task(name='audit_log_prune_tasks.prune_audit_logs')
def prune_audit_logs():
    """Report AuditAccessLog rows older than AUDIT_LOG_RETENTION_DAYS."""
    retention_days = current_app.config.get('AUDIT_LOG_RETENTION_DAYS', 365)
    cutoff = datetime.utcnow() - timedelta(days=retention_days)
    old_count = AuditAccessLog.query.filter(AuditAccessLog.timestamp < cutoff).count()

    logger.info(
        'audit_log_retention: %d append-only rows older than %s (%d-day retention)',
        old_count,
        cutoff.date(),
        retention_days,
    )
    return {'oldRows': old_count, 'cutoff': cutoff.isoformat(), 'deleted': 0}
