import uuid
from datetime import datetime
from . import db


class WebhookDeliveryLog(db.Model):
    """
    Tracks every inbound webhook delivery from ADERM (and future PreRat/ARat).

    Lifecycle:
      received  → payload stored, processing not yet started
      processed → document created, Celery task queued successfully
      failed    → processing raised an exception; eligible for retry
      retried   → a retry attempt is in flight
      rejected  → permanently rejected (bad payload, unknown audit, etc.) — no retry

    retry_count and next_retry_at drive the webhook_retry beat task.
    """

    __tablename__ = 'webhook_delivery_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Source & event
    source = db.Column(db.String(20), nullable=False, index=True)   # 'aderm' | 'prerat' | 'arat'
    event_type = db.Column(db.String(50), nullable=False, index=True)  # 'document_approved' | 'document_rejected' | etc.

    # Status
    status = db.Column(db.String(20), nullable=False, default='received', index=True)
    # received | processed | failed | retried | rejected | dead_letter

    # Raw payload — stored so we can replay on retry
    payload = db.Column(db.JSON, nullable=False, default=dict)

    # Links to created records (nullable — only set on success)
    document_id = db.Column(db.String(36), db.ForeignKey('documents.id'), nullable=True, index=True)
    audit_id = db.Column(db.String(36), nullable=True, index=True)

    # Error tracking
    error_message = db.Column(db.Text, nullable=True)
    retry_count = db.Column(db.Integer, nullable=False, default=0)
    next_retry_at = db.Column(db.DateTime, nullable=True, index=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    processed_at = db.Column(db.DateTime, nullable=True)

    # Relationship
    document = db.relationship('Document', foreign_keys=[document_id])

    def __repr__(self):
        return f'<WebhookDeliveryLog {self.source}/{self.event_type} {self.status}>'

    def to_dict(self):
        return {
            'id': self.id,
            'source': self.source,
            'eventType': self.event_type,
            'status': self.status,
            'auditId': self.audit_id,
            'documentId': self.document_id,
            'errorMessage': self.error_message,
            'retryCount': self.retry_count,
            'nextRetryAt': self.next_retry_at.isoformat() if self.next_retry_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'processedAt': self.processed_at.isoformat() if self.processed_at else None,
            'payload': self.payload,
        }

    @classmethod
    def create(cls, source, event_type, payload, audit_id=None):
        """Create a new log entry in 'received' state and flush to DB."""
        log = cls(
            source=source,
            event_type=event_type,
            payload=payload,
            audit_id=audit_id,
            status='received',
        )
        db.session.add(log)
        db.session.flush()   # get the ID without committing
        return log

    def mark_processed(self, document_id=None):
        self.status = 'processed'
        self.document_id = document_id
        self.processed_at = datetime.utcnow()
        self.error_message = None

    def mark_failed(self, error: str, next_retry_at=None):
        self.status = 'failed'
        self.error_message = str(error)[:2000]
        self.next_retry_at = next_retry_at

    def mark_rejected(self, reason: str):
        self.status = 'rejected'
        self.error_message = str(reason)[:2000]
        self.processed_at = datetime.utcnow()

    def mark_dead_letter(self, reason: str):
        """Move a permanently failed webhook to dead-letter state for manual intervention."""
        self.status = 'dead_letter'
        self.error_message = str(reason)[:2000]
        self.processed_at = datetime.utcnow()

    def reprocess(self):
        """Reset a dead-letter webhook for manual retry."""
        self.status = 'failed'
        self.error_message = None
        self.retry_count = 0
        self.next_retry_at = datetime.utcnow()
