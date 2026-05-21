import uuid
from datetime import datetime
from . import db


# Standard ECAP exception template columns — these are the target fields
# that every generated Excel must contain, in this order.
ECAP_COLUMNS = [
    'Exception ID',
    'Exception Description',
    'Root Cause',
    'Risk Category',
    'Risk Level',
    'Department / Business Unit',
    'Process Area',
    'Control Reference',
    'Control Objective',
    'Exception Type',
    'Financial Impact',
    'Date Identified',
    'Auditor',
    'Management Response',
    'Action Owner',
    'Target Remediation Date',
    'Status',
]


class FormaJob(db.Model):
    """
    Tracks a single ECAP Forma mapping + generation job.

    Lifecycle:
        uploaded        — source file received, columns extracted
        ai_mapping      — Celery task is proposing column mappings
        awaiting_review — AI proposal ready, waiting for human approval
        approved        — human approved the mapping
        generating      — openpyxl is writing the ECAP Excel
        ready           — output file is ready for download
        emailed         — output file has been distributed by email
        failed          — an unrecoverable error occurred
    """

    __tablename__ = 'forma_jobs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Optional link to an audit
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=True, index=True)

    # Who created this job
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)

    # Current processing state
    status = db.Column(db.String(30), nullable=False, default='uploaded', index=True)

    # Source file info
    source_filename = db.Column(db.String(255), nullable=False)
    source_path = db.Column(db.String(500), nullable=False)   # server-side temp path
    source_columns = db.Column(db.JSON)                        # list of header strings
    source_row_count = db.Column(db.Integer, default=0)

    # Column mappings
    # Format: { "Source Column Name": "ECAP Column Name" | null }
    # null means the column is skipped / not mapped
    ai_mapping = db.Column(db.JSON)          # proposed by Qwen
    approved_mapping = db.Column(db.JSON)    # finalised by human

    # AI confidence scores per column { "Source Column Name": 0.0–1.0 }
    ai_confidence = db.Column(db.JSON)

    # Output
    output_filename = db.Column(db.String(255))
    output_path = db.Column(db.String(500))

    # Email distribution
    email_recipients = db.Column(db.JSON)    # list of email addresses
    email_subject = db.Column(db.String(255))
    email_sent_at = db.Column(db.DateTime)

    # Error tracking
    error = db.Column(db.Text)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    audit = db.relationship('Audit')
    creator = db.relationship('User')

    def __repr__(self):
        return f'<FormaJob {self.id} status={self.status}>'

    def to_dict(self):
        return {
            'id': self.id,
            'auditId': self.audit_id,
            'createdBy': self.created_by,
            'status': self.status,
            'sourceFilename': self.source_filename,
            'sourceColumns': self.source_columns or [],
            'sourceRowCount': self.source_row_count,
            'aiMapping': self.ai_mapping,
            'approvedMapping': self.approved_mapping,
            'aiConfidence': self.ai_confidence,
            'outputFilename': self.output_filename,
            'emailRecipients': self.email_recipients or [],
            'emailSentAt': self.email_sent_at.isoformat() if self.email_sent_at else None,
            'error': self.error,
            'createdAt': self.created_at.isoformat(),
            'updatedAt': self.updated_at.isoformat(),
        }
