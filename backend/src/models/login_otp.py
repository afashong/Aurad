import uuid
from datetime import datetime

from . import db


class LoginOtp(db.Model):
    """Hashed email OTP used for passwordless login."""

    __tablename__ = 'login_otps'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email = db.Column(db.String(255), nullable=False, index=True)
    code_hash = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    used_at = db.Column(db.DateTime, nullable=True, index=True)
    verified_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def mark_used(self) -> None:
        now = datetime.utcnow()
        self.verified_at = now
        self.used_at = now
