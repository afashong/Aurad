import uuid
from datetime import datetime
from . import db


class Document(db.Model):
    """Document management model"""

    __tablename__ = 'documents'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    file_path = db.Column(db.String(500), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=False)
    mime_type = db.Column(db.String(100))
    document_type = db.Column(db.String(50), index=True)  # evidence, report, policy, etc.

    # Relationships
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), index=True)
    uploaded_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)

    # Metadata
    description = db.Column(db.Text)
    tags = db.Column(db.JSON)
    doc_metadata = db.Column(db.JSON)

    # ADERM integration
    source = db.Column(db.String(20), nullable=False, default='manual')  # 'manual' | 'aderm'
    status = db.Column(db.String(20), nullable=False, default='active', index=True)  # 'active' | 'approved' | 'parsed' | 'failed'
    external_id = db.Column(db.String(255))      # ADERM's document ID
    external_url = db.Column(db.String(1000))     # Download URL provided by ADERM
    parsed_at = db.Column(db.DateTime)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    audit = db.relationship('Audit', back_populates='documents')
    uploader = db.relationship('User')

    def __repr__(self):
        return f'<Document {self.filename}>'

    def to_dict(self):
        """Convert document to dictionary"""
        return {
            'id': self.id,
            'filename': self.filename,
            'originalFilename': self.original_filename,
            'filePath': self.file_path,
            'fileSize': self.file_size,
            'mimeType': self.mime_type,
            'documentType': self.document_type,
            'auditId': self.audit_id,
            'uploadedBy': self.uploaded_by,
            'description': self.description,
            'tags': self.tags,
            'metadata': self.doc_metadata,
            'source': self.source,
            'status': self.status,
            'externalId': self.external_id,
            'externalUrl': self.external_url,
            'parsedAt': self.parsed_at.isoformat() if self.parsed_at else None,
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }
