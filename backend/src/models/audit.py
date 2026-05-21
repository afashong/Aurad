import uuid
from datetime import datetime
from sqlalchemy import func, select
from sqlalchemy.ext.hybrid import hybrid_property
from . import db
from ..constants import is_restricted_audit_type, UserRole, AuditStatus


class Audit(db.Model):
    """Audit records model"""

    __tablename__ = 'audits'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    audit_code = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(255), nullable=False)
    audit_type = db.Column(db.String(50), nullable=False, index=True)  # retail_banking, hr_audit, finance_audit, etc.
    status = db.Column(db.String(50), nullable=False, default=AuditStatus.PLANNING, index=True)
    phase = db.Column(db.String(50))
    progress = db.Column(db.Integer, default=0)

    # Relationships
    assigned_to = db.Column(db.String(36), db.ForeignKey('users.id'), index=True)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), index=True)
    department = db.Column(db.String(100), index=True)

    # Audit details
    description = db.Column(db.Text)
    objectives = db.Column(db.JSON)
    scope = db.Column(db.Text)
    findings_count = db.Column(db.Integer, default=0)
    risk_level = db.Column(db.String(20))  # low, medium, high, critical

    # Dates
    start_date = db.Column(db.Date)
    target_completion_date = db.Column(db.Date)
    actual_completion_date = db.Column(db.Date)
    last_reminded_at = db.Column(db.Date, nullable=True)  # set by deadline reminder task

    # ADERM integration
    auto_parse_documents = db.Column(db.Boolean, nullable=False, default=False)

    # Metadata
    audit_metadata = db.Column(db.JSON)
    tags = db.Column(db.JSON)

    # Agent workflow checkpoint — stores partial step results so that a
    # retried or resumed workflow can skip already-completed steps.
    # Format: { "step_0_<agent>_<task_type>": <result_dict>, ... }
    # Set to NULL when no workflow has run or a new workflow starts fresh.
    workflow_checkpoint = db.Column(db.JSON, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Soft delete — set by DELETE /audits/<id>, never hard-deleted.
    # All list and lookup queries must filter WHERE deleted_at IS NULL.
    # Keeping the row preserves FK integrity for findings, documents, and reports.
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    # Relationships
    assigned_user = db.relationship('User', back_populates='assigned_audits', foreign_keys=[assigned_to])
    created_by_user = db.relationship('User', back_populates='created_audits', foreign_keys=[created_by])
    documents = db.relationship('Document', back_populates='audit', lazy='dynamic')
    reports = db.relationship('Report', back_populates='audit', lazy='dynamic')
    findings = db.relationship('Finding', back_populates='audit', lazy='dynamic')
    evidence = db.relationship('Evidence', back_populates='audit', lazy='dynamic')
    meetings = db.relationship('Meeting', back_populates='audit', lazy='dynamic')
    approvals = db.relationship('Approval', back_populates='audit', lazy='dynamic')
    document_requests = db.relationship('DocumentRequest', back_populates='audit', lazy='dynamic')
    risk_scores = db.relationship('RiskScore', back_populates='audit', lazy='dynamic')

    # ── Live findings count ───────────────────────────────────────────────────
    # `findings_count` is a cached counter updated on create/delete (fast,
    # used for display).  `live_findings_count` is authoritative: it always
    # issues a COUNT query against the findings table.  Use it in reconciliation
    # tasks and anywhere stale-counter correctness matters.

    @hybrid_property
    def live_findings_count(self) -> int:
        """Issue a live COUNT(*) — authoritative, never stale."""
        from .finding import Finding  # local import to avoid circular
        return db.session.query(func.count(Finding.id)).filter(
            Finding.audit_id == self.id
        ).scalar() or 0

    @live_findings_count.expression
    def live_findings_count(cls):
        """SQL expression form — usable in filter/order_by."""
        from .finding import Finding
        return (
            select(func.count(Finding.id))
            .where(Finding.audit_id == cls.id)
            .correlate(cls)
            .scalar_subquery()
        )

    def __repr__(self):
        return f'<Audit {self.audit_code}: {self.name}>'

    def to_dict(self, include_details=False):
        """Convert audit to dictionary"""
        data = {
            'id': self.id,
            'auditCode': self.audit_code,
            'name': self.name,
            'auditType': self.audit_type,
            'status': self.status,
            'phase': self.phase,
            'progress': self.progress,
            'assignedTo': self.assigned_to,
            'department': self.department,
            'findingsCount': self.findings_count,
            'riskLevel': self.risk_level,
            'startDate': self.start_date.isoformat() if self.start_date else None,
            'targetCompletionDate': self.target_completion_date.isoformat() if self.target_completion_date else None,
            'actualCompletionDate': self.actual_completion_date.isoformat() if self.actual_completion_date else None,
            'tags': self.tags,
            'autoParseDocuments': self.auto_parse_documents,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_details:
            data.update({
                'description': self.description,
                'objectives': self.objectives,
                'scope': self.scope,
                'metadata': self.audit_metadata,
                'createdBy': self.created_by,
                'assignedUser': self.assigned_user.to_dict() if self.assigned_user else None,
                'createdByUser': self.created_by_user.to_dict() if self.created_by_user else None,
            })

        return data

    @staticmethod
    def is_restricted_type(audit_type):
        """Check if audit type is restricted (HR or Finance)"""
        return is_restricted_audit_type(audit_type)

    @staticmethod
    def can_access(user_role, audit_type):
        """Check if user role can access audit type"""
        if Audit.is_restricted_type(audit_type):
            return user_role in (UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN)
        return True  # All roles can access non-restricted audits
