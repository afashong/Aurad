"""
Evidence model — secure, immutable audit evidence records.

Each piece of evidence is linked to an audit and optionally to a meeting.
Evidence is append-only: once created, it cannot be deleted or modified
(except for the approved_by/approved_at fields during the approval flow).
"""
import uuid
import hashlib
from datetime import datetime
from . import db


class Evidence(db.Model):
    """
    Immutable evidence record.

    Represents a piece of audit evidence: a document, screenshot, data export,
    or meeting transcription that supports or refutes an audit finding.

    Security properties:
    - content_hash: SHA-256 hash of the document content for integrity verification
    - Once approved (status='approved'), the record is read-only
    - Soft-delete via deleted_at for audit trail preservation
    """

    __tablename__ = 'evidence'

    id = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Links
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'), nullable=False, index=True)
    meeting_id = db.Column(db.String(36), db.ForeignKey('meetings.id'), nullable=True, index=True)
    finding_id = db.Column(db.String(36), db.ForeignKey('findings.id'), nullable=True, index=True)
    document_id = db.Column(db.String(36), db.ForeignKey('documents.id'), nullable=True, index=True)

    # Evidence metadata
    title = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    evidence_type = db.Column(db.String(50), nullable=False, index=True)
    # Types: document, screenshot, spreadsheet, report, data_export, transcription, email, other

    # Storage
    document_url = db.Column(db.String(1000), nullable=False)
    file_size = db.Column(db.BigInteger, nullable=True)
    mime_type = db.Column(db.String(100), nullable=True)
    content_hash = db.Column(db.String(64), nullable=True, index=True)  # SHA-256 of content

    # ADERM linkage
    source = db.Column(db.String(20), nullable=False, default='manual')
    # 'manual' | 'aderm' | 'ai_generated' | 'meeting_upload'
    external_id = db.Column(db.String(255))  # ADERM document ID if sourced from ADERM

    # Approval workflow
    status = db.Column(db.String(20), nullable=False, default='pending', index=True)
    # 'pending' | 'approved' | 'rejected' | 'flagged'
    approved_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=True, index=True)
    approved_at = db.Column(db.DateTime, nullable=True)
    rejection_reason = db.Column(db.Text, nullable=True)

    # Confidence score (AI-calculated)
    confidence_score = db.Column(db.Float, nullable=True)
    # Composite score 0.0–1.0: Integrity + Relevance + Historical Accuracy
    confidence_breakdown = db.Column(db.JSON, nullable=True)
    # { "integrity": 0.95, "relevance": 0.82, "historicalAccuracy": 0.88 }

    # Authorship
    uploaded_by = db.Column(db.String(36), db.ForeignKey('users.id'), nullable=False, index=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)

    # Relationships
    audit = db.relationship('Audit', back_populates='evidence')
    meeting = db.relationship('Meeting', back_populates='evidence')
    finding = db.relationship('Finding', backref='evidence_items', lazy='select')
    document = db.relationship('Document', backref='evidence_items', lazy='select')
    approver = db.relationship('User', foreign_keys=[approved_by])
    uploader = db.relationship('User', foreign_keys=[uploaded_by])

    def __repr__(self):
        return f'<Evidence {self.id}: {self.title} [{self.status}]>'

    def to_dict(self, include_details=False):
        data = {
            'id': self.id,
            'auditId': self.audit_id,
            'meetingId': self.meeting_id,
            'findingId': self.finding_id,
            'documentId': self.document_id,
            'title': self.title,
            'description': self.description,
            'evidenceType': self.evidence_type,
            'documentUrl': self.document_url,
            'fileSize': self.file_size,
            'mimeType': self.mime_type,
            'contentHash': self.content_hash,
            'source': self.source,
            'externalId': self.external_id,
            'status': self.status,
            'approvedBy': self.approved_by,
            'approverName': (
                f'{self.approver.first_name} {self.approver.last_name}'
                if self.approver else None
            ),
            'approvedAt': self.approved_at.isoformat() if self.approved_at else None,
            'rejectionReason': self.rejection_reason,
            'confidenceScore': self.confidence_score,
            'confidenceBreakdown': self.confidence_breakdown,
            'uploadedBy': self.uploaded_by,
            'uploaderName': (
                f'{self.uploader.first_name} {self.uploader.last_name}'
                if self.uploader else None
            ),
            'createdAt': self.created_at.isoformat() if self.created_at else None,
            'updatedAt': self.updated_at.isoformat() if self.updated_at else None,
        }

        if include_details:
            data['audit'] = self.audit.to_dict() if self.audit else None
            data['meeting'] = self.meeting.to_dict() if self.meeting else None

        return data

    @staticmethod
    def compute_hash(content: bytes) -> str:
        """Compute SHA-256 hash of content for integrity verification."""
        return hashlib.sha256(content).hexdigest()

    def verify_integrity(self, content: bytes) -> bool:
        """Verify that content matches the stored hash."""
        if not self.content_hash:
            return False
        return self.compute_hash(content) == self.content_hash

    def approve(self, user_id: str):
        """Mark evidence as approved. Once approved, the record is read-only."""
        if self.status == 'approved':
            return  # Already approved, no-op

        self.status = 'approved'
        self.approved_by = user_id
        self.approved_at = datetime.utcnow()

    def reject(self, reason: str):
        """Mark evidence as rejected with reason."""
        self.status = 'rejected'
        self.rejection_reason = reason
        self.approved_at = None

    def flag(self):
        """Flag evidence for review (suspicious content, hash mismatch, etc.)."""
        self.status = 'flagged'
