"""
AuditCategory model — extensible list of audit types.
Seeded with Ecobank standard categories; Super Admin and AI orchestrator
can add new categories at runtime via POST /api/audits/types.
"""
from datetime import datetime
from . import db


class AuditCategory(db.Model):
    __tablename__ = 'audit_categories'

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    label = db.Column(db.String(200), nullable=False)
    group = db.Column(db.String(100), nullable=False, default='General')
    is_restricted = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    created_by = db.Column(db.String(100), nullable=True)  # username or 'system'

    def to_dict(self):
        return {
            'id': self.id,
            'slug': self.slug,
            'label': self.label,
            'group': self.group,
            'is_restricted': self.is_restricted,
            'is_active': self.is_active,
            'created_at': self.created_at.isoformat(),
            'created_by': self.created_by,
        }

    @classmethod
    def seed(cls):
        """
        Idempotent seed — only inserts rows that don't already exist.
        Called from app startup after db.create_all().
        """
        initial = [
            # ── Business Lines ──────────────────────────────────────────────
            ('cib_payments',             'CIB, Payments, Remittances & Fintech, Enterprise', 'Business Line', False),
            ('consumer_commercial',      'Consumer & Commercial',                             'Business Line', False),
            ('ecobank_business_services','Ecobank Business Services (EBS)',                   'Business Line', False),
            ('finance_audit',            'Finance',                                            'Business Line', True),
            ('hr_audit',                 'Human Resources (HR)',                               'Business Line', True),
            ('tech_infrastructure',      'Technology Infrastructure Engineering',              'Business Line', False),
            ('tech_operations',          'Technology Operations & Products',                   'Business Line', False),
            # ── Compliance & Standards ───────────────────────────────────────
            ('iso_20000',               'ISO 20000 — Service Management',                    'Compliance',    False),
            ('iso_27001',               'ISO 27001 — Information Security Management',        'Compliance',    False),
            ('iso_27701',               'ISO 27701 — Privacy Information Management (PIMS)',  'Compliance',    False),
            ('iso_22301',               'ISO 22301 — Business Continuity Management',         'Compliance',    False),
            ('swift_csp',               'SWIFT Customer Security Program (CSP)',              'Compliance',    False),
            ('pci_dss',                 'PCI DSS — Payment Card Industry Data Security',      'Compliance',    False),
            # ── Technology & Risk ────────────────────────────────────────────
            ('digital_product_review',  'Digital Product Review',                            'Technology',    False),
            ('data_center',             'Data Center (Accra & Lagos)',                        'Technology',    False),
            ('cybersecurity_risk',      'Cybersecurity Risk Assessment',                      'Technology',    False),
            ('cloud_security',          'Cloud Security Review',                              'Technology',    False),
            ('data_governance',         'Data Governance and Management',                     'Technology',    False),
            ('it_change_management',    'IT Change Management',                               'Technology',    False),
            # ── Legacy / General (kept for backward compat) ─────────────────
            ('retail_banking',          'Retail Banking',                                     'Business Line', False),
            ('operational_audit',       'Operational Audit',                                  'General',       False),
        ]
        for slug, label, group, restricted in initial:
            if not cls.query.filter_by(slug=slug).first():
                db.session.add(cls(
                    slug=slug, label=label, group=group,
                    is_restricted=restricted, created_by='system'
                ))
        db.session.commit()
