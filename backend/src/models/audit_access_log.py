import uuid
import hashlib
import json
from datetime import datetime
from . import db
from ..services.data_classification import ensure_classification
from ..services.redaction import redact_obj, redact_text


def _truncate(value, max_len):
    if value is None:
        return None
    return str(value)[:max_len]


class AuditAccessLog(db.Model):
    """Audit trail for security and access logging"""

    __tablename__ = 'audit_access_logs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True, index=True)  # Nullable for failed login attempts
    resource_type = db.Column(db.String(100), nullable=False, index=True)
    resource_id = db.Column(db.String(36), index=True)
    action = db.Column(db.String(50), nullable=False, index=True)
    success = db.Column(db.Boolean, default=True, nullable=False)
    ip_address = db.Column(db.String(45))
    user_agent = db.Column(db.String(500))
    details = db.Column(db.JSON)
    error_message = db.Column(db.Text)
    previous_hash = db.Column(db.String(64), nullable=True)
    entry_hash = db.Column(db.String(64), nullable=False, index=True, default='')
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    # Relationship
    user = db.relationship('User', back_populates='access_logs')

    def __repr__(self):
        return f'<AuditAccessLog {self.user_id}:{self.action}:{self.resource_type}>'

    def to_dict(self):
        """Convert log entry to dictionary"""
        return {
            'id': self.id,
            'userId': self.user_id,
            'username': self.user.username if self.user else None,
            'resourceType': self.resource_type,
            'resourceId': self.resource_id,
            'action': self.action,
            'success': self.success,
            'ipAddress': self.ip_address,
            'userAgent': self.user_agent,
            'details': self.details,
            'errorMessage': self.error_message,
            'previousHash': self.previous_hash,
            'entryHash': self.entry_hash,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
        }

    def _hash_payload(self):
        payload = {
            'id': self.id,
            'user_id': self.user_id,
            'resource_type': self.resource_type,
            'resource_id': self.resource_id,
            'action': self.action,
            'success': self.success,
            'ip_address': self.ip_address,
            'user_agent': self.user_agent,
            'details': self.details,
            'error_message': self.error_message,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None,
            'previous_hash': self.previous_hash,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(',', ':'), default=str)
        return hashlib.sha256(encoded.encode('utf-8')).hexdigest()

    def seal(self):
        """Calculate the tamper-evident hash for this append-only log row."""
        self.entry_hash = self._hash_payload()

    @staticmethod
    def log_access(user_id, resource_type, action, resource_id=None, success=True,
                   ip_address=None, user_agent=None, details=None, error_message=None):
        """Create an audit log entry.

        Commit only when the session has no unrelated pending changes. This
        keeps read-only access logs durable while avoiding a premature commit
        of an in-flight business operation that later rolls back.
        """
        has_pending_work = bool(db.session.new or db.session.dirty or db.session.deleted)
        classified_details = ensure_classification(details, resource_type)
        previous_hash = None
        with db.session.no_autoflush:
            previous = (
                AuditAccessLog.query
                .order_by(AuditAccessLog.timestamp.desc(), AuditAccessLog.id.desc())
                .first()
            )
            if previous:
                previous_hash = previous.entry_hash
        log_entry = AuditAccessLog(
            user_id=user_id,
            resource_type=_truncate(resource_type, 100),
            resource_id=_truncate(resource_id, 36),
            action=_truncate(action, 50),
            success=success,
            ip_address=_truncate(ip_address, 45),
            user_agent=_truncate(user_agent, 500),
            details=redact_obj(classified_details),
            error_message=redact_text(error_message) if error_message else None,
            previous_hash=previous_hash,
            timestamp=datetime.utcnow(),
        )
        log_entry.seal()
        db.session.add(log_entry)
        if has_pending_work:
            db.session.flush()
        else:
            db.session.commit()
        return log_entry

    @staticmethod
    def get_user_activity(user_id, limit=50):
        """Get recent activity for a user"""
        return AuditAccessLog.query.filter_by(user_id=user_id)\
            .order_by(AuditAccessLog.timestamp.desc())\
            .limit(limit)\
            .all()

    @staticmethod
    def get_system_logs(limit=100, offset=0, action=None, resource_type=None, success=None):
        """Get system-wide audit logs with optional filters and pagination."""
        query = AuditAccessLog.query

        if action:
            query = query.filter_by(action=action)
        if resource_type:
            query = query.filter_by(resource_type=resource_type)
        if success is not None:
            query = query.filter_by(success=success)

        return query.order_by(AuditAccessLog.timestamp.desc())\
            .offset(offset)\
            .limit(limit)\
            .all()

    @staticmethod
    def get_security_events(limit=50, offset=0):
        """Get security-related events (failed logins, unauthorized access, etc.)"""
        return AuditAccessLog.query.filter(
            db.or_(
                AuditAccessLog.success == False,
                AuditAccessLog.action.in_(['login_failed', 'unauthorized_access', 'permission_denied'])
            )
        ).order_by(AuditAccessLog.timestamp.desc())\
            .offset(offset)\
            .limit(limit)\
            .all()

    @staticmethod
    def count_security_events():
        """Return total count of security-related events."""
        return AuditAccessLog.query.filter(
            db.or_(
                AuditAccessLog.success == False,
                AuditAccessLog.action.in_(['login_failed', 'unauthorized_access', 'permission_denied'])
            )
        ).count()
