import uuid
from datetime import datetime
from . import db


class ReportTemplate(db.Model):
    """User-created and system-default report templates"""

    __tablename__ = 'report_templates'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = db.Column(db.String(255), nullable=False, unique=True)
    description = db.Column(db.Text)
    report_type = db.Column(db.String(50))       # draft | interim | final | summary
    template_type = db.Column(db.String(20), nullable=False, default='pdf')
    # template_type: pdf | docx | xlsx | pptx
    
    template_url = db.Column(db.String(1000), nullable=True)
    # URL to the template file (stored externally or in file system)
    
    content = db.Column(db.Text, nullable=True)
    # For PDF/text templates - the actual content/markdown
    
    sections = db.Column(db.JSON)                # ["Section name", ...]
    audit_types = db.Column(db.JSON)             # ["Operational", "IT", ...]
    is_default = db.Column(db.Boolean, default=False, nullable=False)
    created_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True, index=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True)

    creator = db.relationship('User', foreign_keys=[created_by])

    def __repr__(self):
        return f'<ReportTemplate {self.name}>'

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'reportType': self.report_type,
            'templateType': self.template_type,
            'templateUrl': self.template_url,
            'sections': self.sections or [],
            'auditTypes': self.audit_types or [],
            'isDefault': self.is_default,
            'createdBy': self.created_by,
            'creatorName': (
                f'{self.creator.first_name} {self.creator.last_name}'
                if self.creator else None
            ),
            'createdAt': self.created_at.isoformat() if self.created_at else None,
        }
