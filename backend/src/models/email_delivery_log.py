import uuid
from datetime import datetime
from . import db


class EmailDeliveryLog(db.Model):
    """
    Tracks outbound emails that failed to send, for durable background retry.

    Lifecycle:
      failed      → SMTP send raised; eligible for retry
      retried     → a retry attempt is in flight
      delivered   → a retried send succeeded
      dead_letter → exceeded max retry attempts — needs manual intervention

    retry_count and next_retry_at drive the notification_tasks.retry_failed_emails
    beat task.
    """

    __tablename__ = 'email_delivery_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    to_email = db.Column(db.JSON, nullable=False)
    cc = db.Column(db.JSON, nullable=True)
    bcc = db.Column(db.JSON, nullable=True)
    subject = db.Column(db.String(500), nullable=False)
    html_body = db.Column(db.Text, nullable=False)

    status = db.Column(db.String(20), nullable=False, default='failed', index=True)
    # failed | retried | delivered | dead_letter

    error_message = db.Column(db.Text, nullable=True)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    next_retry_at = db.Column(db.DateTime, nullable=True, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    delivered_at = db.Column(db.DateTime, nullable=True)

    def __repr__(self):
        return f'<EmailDeliveryLog {self.to_email} {self.status}>'

    def to_dict(self):
        return {
            'id': self.id,
            'toEmail': self.to_email,
            'subject': self.subject,
            'status': self.status,
            'errorMessage': self.error_message,
            'retryCount': self.retry_count,
            'nextRetryAt': self.next_retry_at.isoformat() if self.next_retry_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'deliveredAt': self.delivered_at.isoformat() if self.delivered_at else None,
        }

    def mark_delivered(self):
        self.status = 'delivered'
        self.delivered_at = datetime.utcnow()
        self.error_message = None

    def mark_failed(self, error, next_retry_at=None):
        self.status = 'failed'
        self.error_message = str(error)[:2000]
        self.next_retry_at = next_retry_at

    def mark_dead_letter(self, reason):
        self.status = 'dead_letter'
        self.error_message = str(reason)[:2000]
        self.next_retry_at = None
