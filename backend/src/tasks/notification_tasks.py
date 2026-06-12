"""
Celery tasks for durable outbound email delivery.

EmailService.send_email() persists an EmailDeliveryLog row whenever an SMTP
send fails (see services/email_service.py). retry_failed_emails is a Celery
beat task that periodically picks up due rows and re-attempts delivery with
exponential back-off, moving permanently-failing rows to 'dead_letter' after
MAX_EMAIL_RETRIES attempts.
"""
import logging
from datetime import datetime, timedelta

from ..extensions import celery
from ..models import db, EmailDeliveryLog
from ..services.email_service import EmailService, _EMAIL_RETRY_LADDER, MAX_EMAIL_RETRIES

logger = logging.getLogger(__name__)


@celery.task(
    name='notification_tasks.retry_failed_emails',
    acks_late=True,
    reject_on_worker_lost=True,
)
def retry_failed_emails():
    """
    Celery beat task — runs every 5 minutes.

    Picks up EmailDeliveryLog entries with status='failed' whose next_retry_at
    is due, re-attempts delivery, and advances the retry counter / back-off
    schedule. Entries that exceed MAX_EMAIL_RETRIES are moved to 'dead_letter'.
    """
    now = datetime.utcnow()

    due = (
        EmailDeliveryLog.query
        .filter(
            EmailDeliveryLog.status == 'failed',
            EmailDeliveryLog.next_retry_at <= now,
        )
        .order_by(EmailDeliveryLog.next_retry_at)
        .limit(50)      # process at most 50 per run to avoid long-running beat tasks
        .all()
    )

    if not due:
        return {'delivered': 0, 'dead_lettered': 0}

    delivered = 0
    dead_lettered = 0

    for entry in due:
        if entry.retry_count >= MAX_EMAIL_RETRIES:
            entry.mark_dead_letter(
                f'Exceeded maximum retry attempts ({MAX_EMAIL_RETRIES}). '
                f'Last error: {entry.error_message}'
            )
            dead_lettered += 1
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            continue

        # Mark as 'retried' so concurrent beat runs skip it
        entry.status = 'retried'
        entry.retry_count += 1
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            continue

        try:
            EmailService._build_and_send(entry.to_email, entry.subject, entry.html_body, entry.cc, entry.bcc)

            entry.mark_delivered()
            db.session.commit()
            delivered += 1
            logger.info('email_retry: delivered log=%s (attempt %d)', entry.id, entry.retry_count)

        except Exception as exc:
            db.session.rollback()
            ladder_idx = min(entry.retry_count, len(_EMAIL_RETRY_LADDER) - 1)
            next_retry = now + timedelta(minutes=_EMAIL_RETRY_LADDER[ladder_idx])
            try:
                entry.mark_failed(error=str(exc), next_retry_at=next_retry)
                db.session.commit()
            except Exception:
                db.session.rollback()
            logger.warning(
                'email_retry: log=%s attempt %d failed: %s — next retry at %s',
                entry.id, entry.retry_count, exc, next_retry,
            )

    logger.info('email_retry complete: delivered=%d dead_lettered=%d', delivered, dead_lettered)
    return {'delivered': delivered, 'dead_lettered': dead_lettered}
