import logging
import uuid
from datetime import datetime
from . import db
import bcrypt
from ..constants import UserRole

_log = logging.getLogger(__name__)


class User(db.Model):
    """User model for authentication and authorization"""

    __tablename__ = 'users'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = db.Column(db.String(255), unique=True, nullable=False, index=True)
    email = db.Column(db.String(255), nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=True)  # Nullable for AD users
    first_name = db.Column(db.String(100))
    last_name = db.Column(db.String(100))
    role = db.Column(
        db.String(50),
        db.CheckConstraint(
            "role IN ('auditor', 'audit_head', 'super_admin')",
            name='ck_users_role',
        ),
        nullable=False,
        index=True,
        default=UserRole.AUDITOR,
    )
    department = db.Column(db.String(100))
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    avatar = db.Column(db.String(500))

    # Onboarding fields
    has_completed_onboarding = db.Column(db.Boolean, default=False)
    employee_id = db.Column(db.String(50))
    experience = db.Column(db.String(50))
    bio = db.Column(db.Text)
    certifications = db.Column(db.JSON)
    skills = db.Column(db.JSON)
    remote_days = db.Column(db.JSON)
    availability = db.Column(db.JSON)
    preferences = db.Column(db.JSON)

    # Two-Factor Authentication
    # Stored encrypted (Fernet AES-128-CBC) when TOTP_ENCRYPTION_KEY is configured.
    # Column widened to String(255) to fit the base64-encoded Fernet token (~140 chars).
    totp_secret = db.Column(db.String(255), nullable=True)   # None = 2FA disabled
    totp_pending_secret = db.Column(db.String(255), nullable=True)
    totp_enabled = db.Column(db.Boolean, default=False, nullable=False)
    totp_backup_codes = db.Column(db.JSON, nullable=True)   # list of unused hashed codes

    # Account lockout
    failed_login_attempts = db.Column(db.Integer, default=0, nullable=False)
    locked_until = db.Column(db.DateTime, nullable=True)

    # Timestamps
    last_login = db.Column(db.DateTime)
    erased_at = db.Column(db.DateTime, nullable=True, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    assigned_audits = db.relationship('Audit', back_populates='assigned_user', foreign_keys='Audit.assigned_to')
    created_audits = db.relationship('Audit', back_populates='created_by_user', foreign_keys='Audit.created_by')
    access_logs = db.relationship('AuditAccessLog', back_populates='user', lazy='dynamic')
    meetings = db.relationship('Meeting', back_populates='creator')
    approvals = db.relationship('Approval', back_populates='approver')

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'

    def set_password(self, password):
        """Hash and set password"""
        self.password_hash = bcrypt.hashpw(
            password.encode('utf-8'),
            bcrypt.gensalt()
        ).decode('utf-8')

    def check_password(self, password):
        """Verify password against hash"""
        if not self.password_hash:
            return False
        return bcrypt.checkpw(
            password.encode('utf-8'),
            self.password_hash.encode('utf-8')
        )

    def set_totp_secret(self, secret: 'str | None') -> None:
        """Encrypt and store a TOTP secret.  Pass None to clear 2FA."""
        if secret is None:
            self.totp_secret = None
            return
        from flask import current_app
        key = current_app.config.get('TOTP_ENCRYPTION_KEY', '')
        if key:
            from cryptography.fernet import Fernet
            f = Fernet(key.encode() if isinstance(key, str) else key)
            self.totp_secret = f.encrypt(secret.encode()).decode()
        else:
            _log.warning(
                'TOTP_ENCRYPTION_KEY is not set — storing TOTP secret in plaintext. '
                'Set this key in .env before enabling 2FA in production.'
            )
            self.totp_secret = secret

    def get_totp_secret(self) -> 'str | None':
        """Decrypt and return the TOTP secret, or None if 2FA is not configured."""
        if not self.totp_secret:
            return None
        from flask import current_app
        key = current_app.config.get('TOTP_ENCRYPTION_KEY', '')
        if not key:
            return self.totp_secret  # no key → treat as plaintext (dev mode)
        from cryptography.fernet import Fernet, InvalidToken
        try:
            f = Fernet(key.encode() if isinstance(key, str) else key)
            return f.decrypt(self.totp_secret.encode()).decode()
        except InvalidToken:
            # Fallback: value may be a legacy plaintext secret written before
            # encryption was enabled.  Return as-is so existing 2FA users are
            # not locked out; ops should re-enrol affected accounts.
            _log.warning(
                'Failed to decrypt totp_secret for user %s — '
                'returning raw value (possible plaintext legacy secret).',
                self.id,
            )
            return self.totp_secret

    def set_totp_pending_secret(self, secret: 'str | None') -> None:
        """Encrypt and store a staged TOTP secret awaiting setup verification."""
        if secret is None:
            self.totp_pending_secret = None
            return
        from flask import current_app
        key = current_app.config.get('TOTP_ENCRYPTION_KEY', '')
        if key:
            from cryptography.fernet import Fernet
            f = Fernet(key.encode() if isinstance(key, str) else key)
            self.totp_pending_secret = f.encrypt(secret.encode()).decode()
        else:
            _log.warning(
                'TOTP_ENCRYPTION_KEY is not set; storing pending TOTP secret in plaintext. '
                'Set this key in .env before enabling 2FA in production.'
            )
            self.totp_pending_secret = secret

    def get_totp_pending_secret(self) -> 'str | None':
        """Decrypt and return the staged TOTP secret, if setup is in progress."""
        if not self.totp_pending_secret:
            return None
        from flask import current_app
        key = current_app.config.get('TOTP_ENCRYPTION_KEY', '')
        if not key:
            return self.totp_pending_secret
        from cryptography.fernet import Fernet, InvalidToken
        try:
            f = Fernet(key.encode() if isinstance(key, str) else key)
            return f.decrypt(self.totp_pending_secret.encode()).decode()
        except InvalidToken:
            _log.warning(
                'Failed to decrypt pending TOTP secret for user %s; returning raw value.',
                self.id,
            )
            return self.totp_pending_secret

    def to_dict(self, include_sensitive=False):
        """Convert user to dictionary"""
        data = {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'firstName': self.first_name,
            'lastName': self.last_name,
            'role': self.role,
            'department': self.department,
            'isActive': self.is_active,
            'isErased': self.erased_at is not None,
            'avatar': self.avatar,
            'hasCompletedOnboarding': self.has_completed_onboarding,
            'totpEnabled': self.totp_enabled,
            'lastLogin': self.last_login.isoformat() if self.last_login else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }

        if self.has_completed_onboarding:
            data['onboardingData'] = {
                'employeeId': self.employee_id,
                'department': self.department,
                'experience': self.experience,
                'bio': self.bio,
                'certifications': self.certifications,
                'skills': self.skills,
                'remoteDays': self.remote_days,
                'availability': self.availability,
                'preferences': self.preferences,
            }

        return data

    def erase_personal_data(self) -> None:
        """Anonymize personal data while preserving audit-history relationships."""
        marker = f'erased-{self.id}'
        self.username = marker
        self.email = f'{marker}@erased.invalid'
        self.first_name = 'Erased'
        self.last_name = 'User'
        self.password_hash = None
        self.avatar = None
        self.employee_id = None
        self.experience = None
        self.bio = None
        self.certifications = None
        self.skills = None
        self.remote_days = None
        self.availability = None
        self.preferences = None
        self.has_completed_onboarding = False
        self.totp_secret = None
        self.totp_pending_secret = None
        self.totp_enabled = False
        self.totp_backup_codes = None
        self.failed_login_attempts = 0
        self.locked_until = None
        self.last_login = None
        self.is_active = False
        self.erased_at = datetime.utcnow()

    def update_last_login(self):
        """Update last login timestamp"""
        self.last_login = datetime.utcnow()
        db.session.commit()

    def complete_onboarding(self, onboarding_data):
        """Complete user onboarding"""
        self.has_completed_onboarding = True
        self.employee_id = onboarding_data.get('employeeId')
        self.department = onboarding_data.get('department') or self.department
        self.experience = onboarding_data.get('experience')
        self.bio = onboarding_data.get('bio')
        self.certifications = onboarding_data.get('certifications')
        self.skills = onboarding_data.get('skills')
        self.remote_days = onboarding_data.get('remoteDays')
        self.availability = onboarding_data.get('availability')
        self.preferences = onboarding_data.get('preferences')
        db.session.commit()
