"""
RevokedToken — server-side JWT blacklist.

When a user logs out, the token's JTI (JWT ID) is stored here.
All auth decorators check this table before accepting a token.
Rows expire naturally; prune_expired() can be called from a maintenance job.
"""
import uuid
from datetime import datetime
from . import db


class RevokedToken(db.Model):
    __tablename__ = 'revoked_tokens'

    id = db.Column(db.String(36), primary_key=True,
                   default=lambda: str(uuid.uuid4()))
    jti = db.Column(db.String(36), unique=True, nullable=False, index=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'),
                        nullable=True, index=True)
    revoked_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)

    @staticmethod
    def revoke(jti: str, user_id: str, expires_at: datetime):
        entry = RevokedToken(jti=jti, user_id=user_id, expires_at=expires_at)
        db.session.add(entry)
        db.session.commit()

    @staticmethod
    def is_revoked(jti: str) -> bool:
        """Return True only if the JTI exists AND its token has not yet expired.

        Filtering on expires_at means the query never touches rows that the
        nightly prune hasn't cleaned yet, keeping the index scan tight even
        when the table has accumulated rows between prune cycles.
        """
        now = datetime.utcnow()
        return RevokedToken.query.filter(
            RevokedToken.jti == jti,
            RevokedToken.expires_at > now,
        ).first() is not None

    @staticmethod
    def prune_expired():
        """Delete already-expired tokens. Call from a scheduled maintenance job."""
        RevokedToken.query.filter(
            RevokedToken.expires_at < datetime.utcnow()
        ).delete()
        db.session.commit()
