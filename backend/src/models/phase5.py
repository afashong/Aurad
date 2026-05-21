"""
Phase 5 Models: Template Versions, Document Requests, Risk Scores
Evidence model is already defined in evidence.py
"""
import uuid
from datetime import datetime
from . import db


class TemplateVersion(db.Model):
    """Version history for report templates"""

    __tablename__ = 'template_versions'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    template_id = db.Column(db.String(36), db.ForeignKey('report_templates.id'), nullable=False, index=True)

    version = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text, nullable=False)

    changed_fields = db.Column(db.JSON)

    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    template = db.relationship('ReportTemplate')

    def to_dict(self):
        return {
            'id': self.id,
            'templateId': self.template_id,
            'version': self.version,
            'content': self.content,
            'changedFields': self.changed_fields,
            'createdBy': self.created_by,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }


class DocumentRequest(db.Model):
    """Document requests sent to ADERM"""

    __tablename__ = 'document_requests'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    aderm_request_id = db.Column(db.String(36), nullable=True, index=True)

    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)

    category = db.Column(db.String(50))
    due_date = db.Column(db.DateTime)

    status = db.Column(db.String(20), nullable=False, default='pending')

    requested_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    audit = db.relationship('Audit', back_populates='document_requests')
    requester = db.relationship('User', foreign_keys=[requested_by])

    def to_dict(self, include_details=False):
        data = {
            'id': self.id,
            'auditId': self.audit_id,
            'adermRequestId': self.aderm_request_id,
            'title': self.title,
            'description': self.description,
            'category': self.category,
            'dueDate': self.due_date.isoformat() if self.due_date else None,
            'status': self.status,
            'requestedBy': self.requested_by,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_details:
            data['requesterName'] = (
                f'{self.requester.first_name} {self.requester.last_name}'
                if self.requester else None
            )
        return data


class RiskScore(db.Model):
    """Risk scores from PreRat (Likelihood × Impact)"""

    __tablename__ = 'risk_scores'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    prerat_id = db.Column(db.String(36), nullable=True, index=True)

    likelihood = db.Column(db.Integer, nullable=False)
    impact = db.Column(db.Integer, nullable=False)

    risk_score = db.Column(db.Float, nullable=False)

    category = db.Column(db.String(50))
    subcategory = db.Column(db.String(50))

    description = db.Column(db.Text)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    audit = db.relationship('Audit', back_populates='risk_scores')

    def to_dict(self, include_details=False):
        data = {
            'id': self.id,
            'auditId': self.audit_id,
            'preratId': self.prerat_id,
            'likelihood': self.likelihood,
            'impact': self.impact,
            'riskScore': self.risk_score,
            'category': self.category,
            'subcategory': self.subcategory,
            'description': self.description,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }
        return data