"""
Celery tasks for document request reminders
Sends auto-chasing reminders for overdue documents
"""
import logging
from datetime import datetime, timedelta
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, name='document_reminders.send_overdue_reminders')
def send_overdue_reminders(self):
    """
    Send reminders for overdue document requests.
    Runs daily via Celery Beat.
    """
    from ..models import DocumentRequest
    from ..services.email_service import EmailService
    
    now = datetime.utcnow()
    seven_days = now + timedelta(days=7)
    three_days = now + timedelta(days=3)
    
    overdue = DocumentRequest.query.filter(
        DocumentRequest.status.in_(['pending', 'sent']),
        DocumentRequest.due_date < now,
    ).all()
    
    results = []
    for req in overdue:
        audit = req.audit
        if not audit or not audit.assigned_to:
            continue
        
        try:
            EmailService.send_document_reminder(audit, req)
            results.append({
                'request_id': req.id,
                'status': 'reminder_sent',
            })
        except Exception as e:
            logger.error(f'Failed to send reminder for {req.id}: {e}')
            results.append({
                'request_id': req.id,
                'status': 'failed',
                'error': str(e),
            })
    
    return {
        'overdue_count': len(overdue),
        'reminders_sent': len(results),
        'results': results,
    }


@shared_task(bind=True, name='document_reminders.send_upcoming_reminders')
def send_upcoming_reminders(self):
    """
    Send advance reminders for upcoming document due dates.
    - 7 days before due
    - 3 days before due
    """
    from ..models import DocumentRequest
    from ..services.email_service import EmailService
    
    now = datetime.utcnow()
    seven_days = now + timedelta(days=7)
    three_days = now + timedelta(days=3)
    
    upcoming_7 = DocumentRequest.query.filter(
        DocumentRequest.status == 'sent',
        DocumentRequest.due_date >= now,
        DocumentRequest.due_date <= seven_days,
    ).all()
    
    upcoming_3 = DocumentRequest.query.filter(
        DocumentRequest.status == 'sent',
        DocumentRequest.due_date >= now,
        DocumentRequest.due_date <= three_days,
    ).all()
    
    results = []
    for req in upcoming_7 + upcoming_3:
        audit = req.audit
        if not audit or not audit.assigned_to:
            continue
        
        days_until = (req.due_date - now).days
        
        try:
            EmailService.send_document_reminder(audit, req, days_until=days_until)
            results.append({
                'request_id': req.id,
                'days_until': days_until,
                'status': 'reminder_sent',
            })
        except Exception as e:
            logger.error(f'Failed to send reminder for {req.id}: {e}')
    
    return {
        'reminders_sent': len(results),
    }