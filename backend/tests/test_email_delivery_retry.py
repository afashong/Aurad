"""
Tests for the durable outbound email delivery retry queue.

EmailService.send_email() queues an EmailDeliveryLog entry whenever SMTP
delivery fails. notification_tasks.retry_failed_emails (Celery beat, every
5 minutes) re-attempts delivery with exponential back-off and dead-letters
entries that exceed MAX_EMAIL_RETRIES.
"""
from datetime import datetime, timedelta
from unittest.mock import patch

from src.models import db as _db, EmailDeliveryLog
from src.services.email_service import EmailService, _EMAIL_RETRY_LADDER, MAX_EMAIL_RETRIES
from src.tasks.notification_tasks import retry_failed_emails


def _make_failed_entry(retry_count=0, next_retry_at=None):
    entry = EmailDeliveryLog(
        to_email=['user@example.com'],
        subject='Test Subject',
        html_body='<p>Body</p>',
        status='failed',
        error_message='SMTP down',
        retry_count=retry_count,
        next_retry_at=next_retry_at or (datetime.utcnow() - timedelta(minutes=1)),
    )
    _db.session.add(entry)
    _db.session.commit()
    return entry


def test_send_email_failure_queues_for_retry(db):
    with patch('src.services.email_service.mail.send', side_effect=Exception('SMTP down')):
        result = EmailService.send_email('user@example.com', 'Subject', '<p>Body</p>')

    assert result is False
    entry = EmailDeliveryLog.query.one()
    assert entry.status == 'failed'
    assert entry.to_email == ['user@example.com']
    assert entry.subject == 'Subject'
    assert entry.retry_count == 0

    expected = datetime.utcnow() + timedelta(minutes=_EMAIL_RETRY_LADDER[0])
    assert abs((entry.next_retry_at - expected).total_seconds()) < 30


def test_send_email_success_does_not_queue(db):
    with patch('src.services.email_service.mail.send', return_value=None):
        result = EmailService.send_email('user@example.com', 'Subject', '<p>Body</p>')

    assert result is True
    assert EmailDeliveryLog.query.count() == 0


def test_retry_failed_emails_delivers_on_success(db):
    entry = _make_failed_entry()

    with patch('src.tasks.notification_tasks.EmailService._build_and_send', return_value=None):
        result = retry_failed_emails()

    assert result == {'delivered': 1, 'dead_lettered': 0}
    refreshed = _db.session.get(EmailDeliveryLog, entry.id)
    assert refreshed.status == 'delivered'
    assert refreshed.retry_count == 1
    assert refreshed.delivered_at is not None


def test_retry_failed_emails_reschedules_on_continued_failure(db):
    entry = _make_failed_entry()

    with patch('src.tasks.notification_tasks.EmailService._build_and_send',
               side_effect=Exception('still down')):
        result = retry_failed_emails()

    assert result == {'delivered': 0, 'dead_lettered': 0}
    refreshed = _db.session.get(EmailDeliveryLog, entry.id)
    assert refreshed.status == 'failed'
    assert refreshed.retry_count == 1
    assert refreshed.next_retry_at > datetime.utcnow()


def test_retry_failed_emails_dead_letters_after_max_retries(db):
    entry = _make_failed_entry(retry_count=MAX_EMAIL_RETRIES)

    result = retry_failed_emails()

    assert result == {'delivered': 0, 'dead_lettered': 1}
    refreshed = _db.session.get(EmailDeliveryLog, entry.id)
    assert refreshed.status == 'dead_letter'


def test_retry_failed_emails_skips_not_yet_due(db):
    _make_failed_entry(next_retry_at=datetime.utcnow() + timedelta(hours=1))

    result = retry_failed_emails()

    assert result == {'delivered': 0, 'dead_lettered': 0}
