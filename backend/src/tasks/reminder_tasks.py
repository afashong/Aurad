"""
Celery tasks for auto-chasing overdue documents and audit participants.

Flow:
  - Runs every 6 hours (configurable via beat schedule)
  - Finds audits with pending/missing documents in their request lists
  - Sends gentle reminder emails to auditors and/or auditees
  - Uses Redis distributed lock to prevent duplicate sends
  - Respects per-audit last_reminded_at cooldown (default 24h between reminders)
"""
import logging
from datetime import datetime, timedelta

from ..extensions import celery
from ..models import db, Audit, User
from ..services.email_service import EmailService

logger = logging.getLogger(__name__)

# Cooldown: minimum hours between reminder emails for the same audit
REMINDER_COOLDOWN_HOURS = 24


def _get_redis_lock(client, lock_key: str, timeout: int = 300) -> bool:
    """
    Acquire a distributed lock in Redis. Returns True if acquired.
    Prevents duplicate reminder runs if multiple beat instances exist.
    """
    return client.set(lock_key, '1', nx=True, ex=timeout)


def _get_overdue_documents_for_audit(audit_id: str) -> list[dict]:
    """
    Find documents that are missing or overdue for an audit.

    Missing: required documents that have no matching submission.
    Overdue: documents submitted past their expected review deadline.

    Returns a list of dicts with document info.
    """
    from ..services.document_request_service import DocumentRequestService

    result = DocumentRequestService.get_missing_documents(audit_id)
    if 'error' in result:
        return []

    return result.get('missingList', [])


@celery.task(
    name='reminder_tasks.send_document_chase_reminders',
    acks_late=True,
    reject_on_worker_lost=True,
)
def send_document_chase_reminders() -> dict:
    """
    Celery beat task — runs every 6 hours.

    Scans active audits that have missing/outdated documents and sends
    gentle auto-chasing reminder emails to the assigned auditor.

    Reminder logic:
    1. Find all active audits with progress < 100%
    2. For each, check if there are missing/outdated documents
    3. If yes and cooldown has passed (last_reminded_at > 24h ago), send email
    4. Update last_reminded_at to prevent duplicate reminders
    """
    import redis as _redis
    from flask import current_app

    # Distributed lock — prevent concurrent reminder runs
    lock_key = 'reminder_tasks:document_chase_lock'
    try:
        redis_client = _redis.from_url(
            current_app.config.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
        )
        if not _get_redis_lock(redis_client, lock_key, timeout=600):
            logger.info('Document chase reminders: another run in progress — skipping')
            return {'sent': 0, 'skipped': 'lock_held'}
    except Exception as redis_exc:
        logger.warning('Redis lock unavailable — proceeding without lock: %s', redis_exc)

    now = datetime.utcnow()
    cooldown_cutoff = now - timedelta(hours=REMINDER_COOLDOWN_HOURS)

    # Find active audits that are still in progress
    active_audits = (
        Audit.query
        .filter(
            Audit.deleted_at.is_(None),
            Audit.status.in_(['planning', 'fieldwork', 'reporting']),
            Audit.progress < 100,
        )
        .all()
    )

    sent = 0
    skipped_cooldown = 0
    skipped_no_missing = 0

    for audit in active_audits:
        # Check cooldown
        if audit.last_reminded_at and audit.last_reminded_at >= cooldown_cutoff:
            skipped_cooldown += 1
            continue

        # Check for missing/overdue documents
        overdue_docs = _get_overdue_documents_for_audit(audit.id)
        if not overdue_docs:
            skipped_no_missing += 1
            continue

        # Get the assigned auditor
        assignee = None
        if audit.assigned_to:
            assignee = db.session.get(User, audit.assigned_to)

        if not assignee:
            logger.warning('Audit %s has no assigned user — skipping reminder', audit.audit_code)
            continue

        # Build reminder email
        total_missing = len(overdue_docs)
        critical_count = sum(1 for d in overdue_docs if d.get('priority') == 'critical')
        high_count = sum(1 for d in overdue_docs if d.get('priority') == 'high')

        # Build the list of document names for the email
        doc_lines = []
        for doc in overdue_docs[:10]:  # Cap at 10 in email body
            priority_badge = ''
            if doc.get('priority') == 'critical':
                priority_badge = ' <span style="color:#E31E24;font-weight:bold;">[CRITICAL]</span>'
            elif doc.get('priority') == 'high':
                priority_badge = ' <span style="color:#FDB71A;font-weight:bold;">[HIGH]</span>'
            doc_lines.append(f'<li>{doc["documentName"]}{priority_badge}</li>')

        remaining_note = ''
        if total_missing > 10:
            remaining_note = f'<p><em>... and {total_missing - 10} more documents.</em></p>'

        subject = (
            f"Action Required: {total_missing} Document{'s' if total_missing != 1 else ''} "
            f"{'Overdue' if any(d.get('status') == 'outdated' for d in overdue_docs) else 'Missing'} "
            f"for {audit.name}"
        )

        html_body = f"""
        <p>Dear {assignee.first_name} {assignee.last_name},</p>
        <p>This is an automated reminder that <strong>{total_missing} document{'s' if total_missing != 1 else ''}</strong>
        {'is' if total_missing == 1 else 'are'} still {'overdue or ' if any(d.get('status') == 'outdated' for d in overdue_docs) else ''}
        missing for audit <strong>{audit.name}</strong> ({audit.audit_code}).</p>

        {f'<p><strong>⚠️ {critical_count} critical-priority</strong> and <strong>{high_count} high-priority</strong> documents require immediate attention.</p>' if critical_count or high_count else ''}

        <p><strong>Documents requiring action:</strong></p>
        <ul>
            {''.join(doc_lines)}
        </ul>
        {remaining_note}

        <p>Please follow up on these documents to ensure the audit stays on track.</p>
        <p><a href="{current_app.config.get('FRONTEND_URL', '')}/dashboard"
              style="background:#003087;color:white;padding:10px 20px;text-decoration:none;border-radius:5px;">
            View Audit Dashboard
        </a></p>
        """

        # Send the email
        if EmailService.send_email(
            to=assignee.email,
            subject=subject,
            html_body=html_body,
        ):
            sent += 1
            # Update cooldown timestamp
            audit.last_reminded_at = now
            logger.info(
                'Document chase reminder sent for audit %s (%d documents)',
                audit.audit_code, total_missing,
            )
        else:
            logger.warning(
                'Failed to send document chase reminder for audit %s',
                audit.audit_code,
            )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.error('Failed to commit last_reminded_at updates', exc_info=True)

    logger.info(
        'Document chase reminders complete: sent=%d, cooldown_skip=%d, no_missing=%d',
        sent, skipped_cooldown, skipped_no_missing,
    )
    return {
        'sent': sent,
        'skipped_cooldown': skipped_cooldown,
        'skipped_no_missing': skipped_no_missing,
    }


@celery.task(
    name='reminder_tasks.send_auditee_document_chase',
    acks_late=True,
    reject_on_worker_lost=True,
)
def send_auditee_document_chase() -> dict:
    """
    Celery beat task — runs daily at 10:00 UTC.

    For audits where the request list has been pushed to ADERM,
    this task checks ADERM for documents that have been submitted
    past their deadline and sends a gentle nudge to the auditor
    to review them in ADERM.

    Unlike the auditor-facing reminders above, this targets the
    *auditee* side — documents that the auditee hasn't submitted yet.
    """
    import redis as _redis
    from flask import current_app

    lock_key = 'reminder_tasks:auditee_chase_lock'
    try:
        redis_client = _redis.from_url(
            current_app.config.get('CELERY_BROKER_URL', 'redis://localhost:6379/0')
        )
        if not _get_redis_lock(redis_client, lock_key, timeout=600):
            logger.info('Auditee chase reminders: another run in progress — skipping')
            return {'sent': 0, 'skipped': 'lock_held'}
    except Exception as redis_exc:
        logger.warning('Redis lock unavailable — proceeding without lock: %s', redis_exc)

    now = datetime.utcnow()
    cooldown_cutoff = now - timedelta(hours=REMINDER_COOLDOWN_HOURS)

    # Find audits that have pushed request lists to ADERM
    active_audits = (
        Audit.query
        .filter(
            Audit.deleted_at.is_(None),
            Audit.status.in_(['planning', 'fieldwork']),
            Audit.audit_metadata.isnot(None),
        )
        .all()
    )

    sent = 0
    skipped_cooldown = 0

    for audit in active_audits:
        # Check if ADERM request was pushed
        metadata = audit.audit_metadata or {}
        if 'adermRequestId' not in metadata:
            continue

        # Check cooldown
        last_pushed = metadata.get('adermRequestPushedAt')
        if last_pushed:
            try:
                pushed_at = datetime.fromisoformat(last_pushed.replace('Z', '+00:00')).replace(tzinfo=None)
                if pushed_at >= cooldown_cutoff:
                    skipped_cooldown += 1
                    continue
            except (ValueError, TypeError):
                pass

        # Poll ADERM for status
        from ..services.aderm_service import ADERMService
        status_result = ADERMService.poll_document_status(audit.id)

        if not status_result.get('success'):
            logger.warning(
                'Failed to poll ADERM status for audit %s: %s',
                audit.audit_code, status_result.get('error'),
            )
            continue

        summary = status_result.get('summary', {})
        overdue = summary.get('overdue', 0)
        not_submitted = summary.get('notSubmitted', 0)

        if not (overdue or not_submitted):
            continue

        assignee = db.session.get(User, audit.assigned_to) if audit.assigned_to else None
        if not assignee:
            continue

        subject = f"Follow-up: {overdue + not_submitted} Document{'s' if overdue + not_submitted != 1 else ''} Pending in ADERM"

        html_body = f"""
        <p>Dear {assignee.first_name} {assignee.last_name},</p>
        <p>A quick update on audit <strong>{audit.name}</strong> ({audit.audit_code}):</p>
        <ul>
            <li><strong>{overdue}</strong> document{'s' if overdue != 1 else ''} {'is' if overdue == 1 else 'are'} overdue in ADERM</li>
            <li><strong>{not_submitted}</strong> document{'s' if not_submitted != 1 else ''} {'has' if not_submitted == 1 else 'have'} not yet been submitted by the auditee</li>
        </ul>
        <p>You may want to follow up with the relevant auditees to keep the audit on schedule.</p>
        <p><a href="{current_app.config.get('FRONTEND_URL', '')}/dashboard"
              style="background:#003087;color:white;padding:10px 20px;text-decoration:none;border-radius:5px;">
            View in AURA
        </a></p>
        """

        if EmailService.send_email(
            to=assignee.email,
            subject=subject,
            html_body=html_body,
        ):
            sent += 1
            metadata['lastAuditeeChaseAt'] = now.isoformat()
            audit.audit_metadata = metadata
            logger.info(
                'Auditee chase reminder sent for audit %s (%d overdue, %d not submitted)',
                audit.audit_code, overdue, not_submitted,
            )

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        logger.error('Failed to commit auditee chase updates', exc_info=True)

    logger.info(
        'Auditee chase reminders complete: sent=%d, cooldown_skip=%d',
        sent, skipped_cooldown,
    )
    return {
        'sent': sent,
        'skipped_cooldown': skipped_cooldown,
    }
