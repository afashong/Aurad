"""
SystemConfig — lightweight key-value store for runtime-configurable settings.

Used for:
  - AI agent parameters (priority, max_concurrent_tasks)
  - LLM model parameters (temperature, top_p, max_tokens)

Keys are namespaced: "agent.<agent_id>.<param>" or "model.<model_name>.<param>".
"""
import uuid
from datetime import datetime
from . import db


class SystemConfig(db.Model):
    __tablename__ = 'system_configs'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    key = db.Column(db.String(255), unique=True, nullable=False, index=True)
    value = db.Column(db.Text, nullable=False)
    updated_by = db.Column(db.String(36), db.ForeignKey('users.id'))
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'key': self.key,
            'value': self.value,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

    @classmethod
    def get(cls, key: str, default: str = None) -> str:
        """Retrieve a config value; return default if not found."""
        row = cls.query.filter_by(key=key).first()
        return row.value if row else default

    @classmethod
    def set(cls, key: str, value: str, user_id: str = None):
        """Upsert a config value."""
        row = cls.query.filter_by(key=key).first()
        if row:
            row.value = value
            row.updated_by = user_id
        else:
            row = cls(key=key, value=value, updated_by=user_id)
            db.session.add(row)
        db.session.commit()
        return row
