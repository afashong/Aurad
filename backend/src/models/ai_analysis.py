import uuid
from datetime import datetime
from . import db


class AiAnalysis(db.Model):
    __tablename__ = 'ai_analyses'

    id = db.Column(db.String(36), primary_key=True,
                   default=lambda: str(uuid.uuid4()))

    document_id = db.Column(db.String(36), db.ForeignKey('documents.id'),
                            nullable=False, index=True)
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'),
                         nullable=True, index=True)
    finding_id = db.Column(db.String(36), db.ForeignKey('findings.id'),
                           nullable=True)

    agent_id      = db.Column(db.String(100), nullable=False, index=True)
    agent_name    = db.Column(db.String(255), nullable=False)
    agent_version = db.Column(db.String(20),  nullable=True)

    analysis_text    = db.Column(db.Text,    nullable=False)
    confidence_score = db.Column(db.Float,   nullable=True, index=True)
    execution_time_ms = db.Column(db.Integer, nullable=True)
    analysis_metadata = db.Column('metadata', db.JSON,    nullable=True)

    created_at = db.Column(db.DateTime, nullable=False,
                           default=datetime.utcnow, index=True)

    # Relationships
    document = db.relationship('Document', backref=db.backref('ai_analyses', lazy='dynamic'))
    audit    = db.relationship('Audit',    backref=db.backref('ai_analyses', lazy='dynamic'))
    finding  = db.relationship('Finding',  backref=db.backref('ai_analyses', lazy='dynamic'))

    def to_dict(self) -> dict:
        return {
            'id':              self.id,
            'documentId':      self.document_id,
            'auditId':         self.audit_id,
            'findingId':       self.finding_id,
            'agentId':         self.agent_id,
            'agentName':       self.agent_name,
            'agentVersion':    self.agent_version,
            'analysisText':    self.analysis_text,
            'confidenceScore': self.confidence_score,
            'executionTimeMs': self.execution_time_ms,
            'metadata':        self.analysis_metadata,
            'createdAt':       self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f'<AiAnalysis agent={self.agent_id!r} '
            f'document={self.document_id} '
            f'confidence={self.confidence_score}>'
        )
