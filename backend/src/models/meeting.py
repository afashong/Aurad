import uuid
from datetime import datetime
from . import db


class Meeting(db.Model):
    """Meeting records for audit phases (pre-scoping, kickoff, comments discussion, closeout)"""

    __tablename__ = 'meetings'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    meeting_type = db.Column(db.String(50), nullable=False)

    title = db.Column(db.String(255), nullable=False)
    minutes = db.Column(db.Text)
    management_response = db.Column(db.Text)

    responses_json = db.Column(db.JSON)
    status = db.Column(db.String(20), nullable=False, default='draft', index=True)

    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)

    meeting_date = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    audit = db.relationship('Audit', back_populates='meetings')
    creator = db.relationship('User', back_populates='meetings')
    evidence = db.relationship('Evidence', back_populates='meeting', lazy='dynamic')

    def to_dict(self, include_details=False):
        data = {
            'id': self.id,
            'auditId': self.audit_id,
            'meetingType': self.meeting_type,
            'title': self.title,
            'minutes': self.minutes,
            'managementResponse': self.management_response,
            'status': self.status,
            'meetingDate': self.meeting_date.isoformat() if self.meeting_date else None,
            'createdBy': self.created_by,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_details:
            data['responsesJson'] = self.responses_json

        return data


class Approval(db.Model):
    """Approval records for audit stage transitions"""

    __tablename__ = 'approvals'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)

    stage = db.Column(db.String(50), nullable=False)

    approver_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False)

    status = db.Column(db.String(20), nullable=False, default='pending')

    comments = db.Column(db.Text)

    approved_at = db.Column(db.DateTime)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    audit = db.relationship('Audit', back_populates='approvals')
    approver = db.relationship('User', back_populates='approvals')

    __table_args__ = (
        db.UniqueConstraint('audit_id', 'stage', 'approver_id', name='uq_approvals_audit_stage_approver'),
    )

    def to_dict(self):
        return {
            'id': self.id,
            'auditId': self.audit_id,
            'stage': self.stage,
            'approverId': self.approver_id,
            'status': self.status,
            'comments': self.comments,
            'approvedAt': self.approved_at.isoformat() if self.approved_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }
