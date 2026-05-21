import uuid
from datetime import datetime
from . import db
from ..constants import ReportStatus


class Report(db.Model):
    """Audit report model"""

    __tablename__ = 'reports'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    title = db.Column(db.String(255), nullable=False)
    report_type = db.Column(db.String(50), nullable=False, index=True)  # draft, final, summary
    status = db.Column(db.String(50), nullable=False, default=ReportStatus.DRAFT, index=True)

    # Relationships
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    approved_by = db.Column(db.String(36), db.ForeignKey('users.id'), index=True)

    # Content
    content = db.Column(db.Text)
    executive_summary = db.Column(db.Text)
    findings = db.Column(db.JSON)
    recommendations = db.Column(db.JSON)

    # Approval workflow
    submitted_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    rejection_reason = db.Column(db.Text)

    # Metadata
    report_metadata = db.Column(db.JSON)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    audit = db.relationship('Audit', back_populates='reports')
    creator = db.relationship('User', foreign_keys=[created_by])
    approver = db.relationship('User', foreign_keys=[approved_by])

    def __repr__(self):
        return f'<Report {self.title} ({self.status})>'

    def to_dict(self, include_content=False):
        """Convert report to dictionary"""
        data = {
            'id': self.id,
            'title': self.title,
            'reportType': self.report_type,
            'status': self.status,
            'auditId': self.audit_id,
            'createdBy': self.created_by,
            'approvedBy': self.approved_by,
            'submittedAt': self.submitted_at.isoformat() if self.submitted_at else None,
            'approvedAt': self.approved_at.isoformat() if self.approved_at else None,
            'rejectionReason': self.rejection_reason,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_content:
            data.update({
                'content': self.content,
                'executiveSummary': self.executive_summary,
                'findings': self.findings,
                'recommendations': self.recommendations,
                'metadata': self.report_metadata,
            })

        return data

    def submit_for_approval(self):
        """Mark report as submitted. Caller is responsible for db.session.commit()."""
        self.status = ReportStatus.SUBMITTED
        self.submitted_at = datetime.utcnow()

    def approve(self, approver_id):
        """Mark report as approved. Caller is responsible for db.session.commit()."""
        self.status = ReportStatus.APPROVED
        self.approved_by = approver_id
        self.approved_at = datetime.utcnow()

    def reject(self, approver_id, reason):
        """Mark report as rejected. Caller is responsible for db.session.commit()."""
        self.status = ReportStatus.REJECTED
        self.approved_by = approver_id
        self.rejection_reason = reason
