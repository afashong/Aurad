import uuid
from datetime import datetime
from . import db
from ..constants import FindingSeverity, FindingStatus


class Finding(db.Model):
    """
    Audit finding record.

    Represents a discrete control gap, risk, or observation raised during
    an audit. Each finding is linked to an audit and optionally assigned to
    a user for remediation.
    """

    __tablename__ = 'findings'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    # Core fields
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    severity = db.Column(db.String(20), nullable=False, default=FindingSeverity.MEDIUM, index=True)
    status = db.Column(db.String(20), nullable=False, default=FindingStatus.OPEN, index=True)

    # Categorisation
    category = db.Column(db.String(100))         # e.g. "Access Control", "Data Protection"
    control_reference = db.Column(db.String(100)) # e.g. "ISO 27001 A.9.4", "PCI DSS Req 7"

    # Remediation
    owner_id = db.Column(db.String(36), db.ForeignKey('users.id'), index=True)
    remediation_deadline = db.Column(db.Date)
    remediation_notes = db.Column(db.Text)
    resolved_at = db.Column(db.DateTime)

    # Authorship
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    audit = db.relationship('Audit', back_populates='findings')
    owner = db.relationship('User', foreign_keys=[owner_id])
    created_by_user = db.relationship('User', foreign_keys=[created_by])

    def __repr__(self):
        return f'<Finding {self.id}: {self.title} [{self.severity}/{self.status}]>'

    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'auditId': self.audit_id,
            'title': self.title,
            'description': self.description,
            'severity': self.severity,
            'status': self.status,
            'category': self.category,
            'controlReference': self.control_reference,
            'ownerId': self.owner_id,
            'ownerName': (
                f'{self.owner.first_name} {self.owner.last_name}'
                if self.owner else None
            ),
            'remediationDeadline': (
                self.remediation_deadline.isoformat()
                if self.remediation_deadline else None
            ),
            'remediationNotes': self.remediation_notes,
            'resolvedAt': self.resolved_at.isoformat() if self.resolved_at else None,
            'createdBy': self.created_by,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    def resolve(self):
        self.status = FindingStatus.RESOLVED
        self.resolved_at = datetime.utcnow()

    def close(self):
        self.status = FindingStatus.CLOSED
