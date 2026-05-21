"""
Chat Conversation model for storing user chat history
"""
from datetime import datetime
from ..models import db


class ChatConversation(db.Model):
    """Stores chat conversation metadata for RAG queries"""
    __tablename__ = 'chat_conversations'

    id = db.Column(db.String(36), primary_key=True)
    user_id = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)
    query = db.Column(db.Text, nullable=False)
    response = db.Column(db.Text)
    summary = db.Column(db.String(255))
    sources = db.Column(db.JSON, default=list)
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'query': self.query,
            'response': self.response,
            'summary': self.summary,
            'sources': self.sources or [],
            'audit_id': self.audit_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }
