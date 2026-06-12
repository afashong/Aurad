import re
import uuid
from datetime import datetime
from . import db


_SLUG_RE = re.compile(r'[^a-z0-9-]+')


def make_slug(value: str) -> str:
    slug = _SLUG_RE.sub('-', (value or '').strip().lower()).strip('-')
    return slug[:120] or 'documentation'


class DocumentationPage(db.Model):
    """Editable in-app help page for AURA users."""

    __tablename__ = 'documentation_pages'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = db.Column(db.String(140), unique=True, nullable=False, index=True)
    title = db.Column(db.String(255), nullable=False)
    summary = db.Column(db.String(500), nullable=True)
    category = db.Column(db.String(80), nullable=False, default='General', index=True)
    content = db.Column(db.Text, nullable=False)
    is_published = db.Column(db.Boolean, nullable=False, default=True, index=True)
    display_order = db.Column(db.Integer, nullable=False, default=100)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    updated_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)

    creator = db.relationship('User', foreign_keys=[created_by])
    updater = db.relationship('User', foreign_keys=[updated_by])

    def to_dict(self, include_content: bool = True):
        data = {
            'id': self.id,
            'slug': self.slug,
            'title': self.title,
            'summary': self.summary,
            'category': self.category,
            'isPublished': self.is_published,
            'displayOrder': self.display_order,
            'createdBy': self.created_by,
            'updatedBy': self.updated_by,
            'updatedByName': (
                f'{self.updater.first_name} {self.updater.last_name}'
                if self.updater else None
            ),
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }
        if include_content:
            data['content'] = self.content
        return data
