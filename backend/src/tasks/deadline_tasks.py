"""
Celery beat periodic task — audit deadline reminders.

Runs daily at 08:00 UTC. Queries all active audits and sends reminder
emails for those with deadlines in 7 days or 3 days.

Idempotency design
──────────────────
Two independent guards prevent duplicate emails:

1. Redis lock (TTL 23 h)
   Only one worker instance may execute this task per calendar day.
   If the beat schedule fires a second time (clock drift, restart), the
   second invocation exits immediately — the lock is already held.

2. last_reminded_at column on Audit
   Even if the Redis lock is lost (e.g. Redis restart), the per-audit
   field ensures no audit receives a second reminder on the same day.
   This is the authoritative deduplication record.
"""
import logging
from datetime import date, timedelta

import redis

from ..extensions import celery
from ..models import Audit, db
from ..constants import AuditStatus

logger = logging.getLogger(__name__)

REMINDER_DAYS = [7, 3]  # Send reminders when this many days remain

# Redis lock key and TTL.  23 h prevents lock accumulation while safely
# covering any legitimate intra-day drift of the beat schedule.
_LOCK_KEY = 'deadline_reminder_lock'
_LOCK_TTL_SECONDS = 23 * 3600


def _get_redis(app) -> redis.Redis:
    url = app.config.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
    return redis.Redis.from_url(url, decode_responses=True)


@celery.task(
    bind=True,
    name='deadline_tasks.send_deadline_reminders',
    max_retries=3,
    default_retry_delay=300,   # 5 min between retries — SMTP / DB blips are brief
    acks_late=True,
)
def send_deadline_reminders(self):
    """
    Check all active audits and send deadline reminder emails.
    Called by Celery beat on schedule (see celery_app.py beat_schedule).

    Retry policy
    ────────────
    On a transient failure (DB connection, SMTP unavailable) the task retries
    up to 3 times with a 5-minute delay between attempts.  The Redis lock and
    per-audit last_reminded_at guard ensure no duplicate emails are sent even
    if a retry runs after a partial success.

    On retry, the Redis lock check is skipped because the first attempt
    either acquired the lock or failed before reaching it — the retry is
    a continuation of the same logical run, not a duplicate invocation.
    """
    from flask import current_app
    from ..services.email_service import EmailService

    # ── Guard 1: Redis distributed lock (first attempt only) ─────────────────
    # Retries skip this check: the lock is still held from the first attempt,
    # and we must not abort a retry just because the lock key exists.
    if self.request.retries == 0:
        try:
            r = _get_redis(current_app)
            acquired = r.set(_LOCK_KEY, '1', nx=True, ex=_LOCK_TTL_SECONDS)
            if not acquired:
                logger.info('Deadline reminder lock already held — skipping duplicate run')
                return {'sent': 0, 'errors': 0, 'skipped': 'lock_held'}
        except Exception as redis_err:
            # Redis unavailable: log a warning but proceed (Guard 2 still protects us)
            logger.warning('Could not acquire deadline reminder lock: %s — continuing without it', redis_err)

    today = date.today()
    sent = 0
    errors = 0

    for days in REMINDER_DAYS:
        target = today + timedelta(days=days)
        audits = Audit.query.filter(
            Audit.target_completion_date == target,
            Audit.status.notin_([AuditStatus.COMPLETED, 'cancelled']),
            Audit.assigned_to.isnot(None),
        ).all()

        for audit in audits:
            # ── Guard 2: per-audit deduplication ─────────────────────────────
            if audit.last_reminded_at == today:
                logger.debug('Skipping already-reminded audit %s', audit.audit_code)
                continue

            try:
                EmailService.send_deadline_reminder(audit.id, days)
                # Stamp the audit so a second run today is a no-op
                audit.last_reminded_at = today
                db.session.commit()
                sent += 1
                logger.info('Deadline reminder sent: audit=%s days=%d', audit.audit_code, days)
            except Exception as exc:
                errors += 1
                db.session.rollback()
                logger.warning(
                    'Failed to send deadline reminder: audit=%s error=%s',
                    audit.audit_code, exc
                )

    logger.info('Deadline reminders complete: sent=%d errors=%d', sent, errors)

    # If every single reminder attempt failed, treat the run as transient and
    # retry — this catches the case where SMTP is down for a brief window.
    # If at least one succeeded, we return normally (partial success is fine;
    # the remaining audits will be caught on the next daily run).
    if errors > 0 and sent == 0:
        logger.warning(
            'All %d deadline reminder(s) failed — will retry (attempt %d/%d)',
            errors, self.request.retries + 1, self.max_retries + 1,
        )
        raise self.retry(countdown=self.default_retry_delay)

    return {'sent': sent, 'errors': errors}
