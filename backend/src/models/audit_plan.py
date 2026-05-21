import uuid
from datetime import datetime
from . import db


class AuditPlan(db.Model):
    """
    Annual audit plan fetched from ARat and cached locally.

    ARat is the system of record for the annual plan. AURA caches the
    response here so the UI can render the Gantt/capacity view even
    when ARat is temporarily unreachable.
    """

    __tablename__ = 'audit_plans'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    year = db.Column(db.Integer, nullable=False, index=True)

    # Flat list of planned audit entries returned by ARat
    # Each entry: { auditCode, name, auditType, department, assignedTo,
    #               startDate, endDate, riskLevel, status, estimatedHours }
    audits = db.Column(db.JSON, nullable=False, default=list)

    # Summary counters (derived from `audits` for quick access)
    total_audits = db.Column(db.Integer, default=0)
    total_estimated_hours = db.Column(db.Integer, default=0)

    # Source tracking
    source = db.Column(db.String(20), nullable=False, default='arat')  # 'arat' | 'manual'
    fetched_at = db.Column(db.DateTime)          # when data was pulled from ARat
    raw_payload = db.Column(db.JSON)             # full ARat response for debugging

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('year', name='uq_audit_plans_year'),
    )

    def __repr__(self):
        return f'<AuditPlan year={self.year} audits={self.total_audits}>'

    def to_dict(self):
        return {
            'id': self.id,
            'year': self.year,
            'audits': self.audits or [],
            'totalAudits': self.total_audits,
            'totalEstimatedHours': self.total_estimated_hours,
            'source': self.source,
            'fetchedAt': self.fetched_at.isoformat() if self.fetched_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }


class AuditorCapacity(db.Model):
    """
    Auditor capacity record for a given year/month, sourced from ARat.

    Tracks how many hours each auditor has available vs. allocated.
    Used to render the capacity utilisation rows in the Gantt view.
    """

    __tablename__ = 'auditor_capacity'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    year = db.Column(db.Integer, nullable=False, index=True)
    month = db.Column(db.Integer, nullable=False)  # 1–12

    available_hours = db.Column(db.Float, default=0.0)   # working hours in this month
    allocated_hours = db.Column(db.Float, default=0.0)   # hours assigned to audits

    source = db.Column(db.String(20), nullable=False, default='arat')
    synced_at = db.Column(db.DateTime)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    __table_args__ = (
        db.UniqueConstraint('user_id', 'year', 'month', name='uq_auditor_capacity_user_year_month'),
    )

    # Relationship
    user = db.relationship('User')

    def __repr__(self):
        return f'<AuditorCapacity user={self.user_id} {self.year}-{self.month:02d}>'

    def to_dict(self):
        return {
            'id': self.id,
            'userId': self.user_id,
            'year': self.year,
            'month': self.month,
            'availableHours': self.available_hours,
            'allocatedHours': self.allocated_hours,
            'utilisation': round(self.allocated_hours / self.available_hours, 2) if self.available_hours else 0,
            'source': self.source,
            'syncedAt': self.synced_at.isoformat() if self.synced_at else None,
        }
