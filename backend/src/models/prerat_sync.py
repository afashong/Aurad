import uuid
from datetime import datetime
from . import db


class PreRatSync(db.Model):
    """
    Records each inbound PreRat assessment sync.

    PreRat POSTs a payload to /webhooks/prerat/sync/<assessment_id>
    containing top risks and a risk score. A Celery task processes the
    payload and patches Audit.scope with the extracted risk summary.
    """

    __tablename__ = 'prerat_syncs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # PreRat identifiers
    assessment_id = db.Column(db.String(255), nullable=False, index=True)
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    # Risk data extracted from the payload
    risk_score = db.Column(db.Float)
    top_risks = db.Column(db.JSON)           # list of { area, level, description }
    recommendations = db.Column(db.JSON)     # list of strings

    # Processing state
    processed = db.Column(db.Boolean, nullable=False, default=False)
    processed_at = db.Column(db.DateTime)
    error = db.Column(db.Text)               # set if processing failed

    # Full raw payload for audit trail / re-processing
    raw_payload = db.Column(db.JSON)

    # Timestamps
    received_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    audit = db.relationship('Audit')

    def __repr__(self):
        return f'<PreRatSync assessment={self.assessment_id} audit={self.audit_id}>'

    def to_dict(self):
        return {
            'id': self.id,
            'assessmentId': self.assessment_id,
            'auditId': self.audit_id,
            'riskScore': self.risk_score,
            'topRisks': self.top_risks or [],
            'recommendations': self.recommendations or [],
            'processed': self.processed,
            'processedAt': self.processed_at.isoformat() if self.processed_at else None,
            'error': self.error,
            'receivedAt': self.received_at.isoformat() if self.received_at else None,
        }
