"""
AURA application-wide constants.

Import from here instead of repeating magic strings in models, routes,
middleware, and seeds. Typos here break at import time rather than silently
granting or denying access at runtime.
"""
import os
from enum import Enum


class UserRole(str, Enum):
    AUDITOR = 'auditor'
    AUDIT_HEAD = 'audit_head'
    SUPER_ADMIN = 'super_admin'

    @classmethod
    def values(cls) -> list:
        return [r.value for r in cls]


class AuditType(str, Enum):
    # Business Lines
    CIB_PAYMENTS             = 'cib_payments'
    CONSUMER_COMMERCIAL      = 'consumer_commercial'
    ECOBANK_BUSINESS_SERVICES= 'ecobank_business_services'
    FINANCE_AUDIT            = 'finance_audit'
    HR_AUDIT                 = 'hr_audit'
    TECH_INFRASTRUCTURE      = 'tech_infrastructure'
    TECH_OPERATIONS          = 'tech_operations'
    # Compliance & Standards
    ISO_20000                = 'iso_20000'
    ISO_27001                = 'iso_27001'
    ISO_27701                = 'iso_27701'
    ISO_22301                = 'iso_22301'
    SWIFT_CSP                = 'swift_csp'
    PCI_DSS                  = 'pci_dss'
    # Technology & Risk
    DIGITAL_PRODUCT_REVIEW   = 'digital_product_review'
    DATA_CENTER              = 'data_center'
    CYBERSECURITY_RISK       = 'cybersecurity_risk'
    CLOUD_SECURITY           = 'cloud_security'
    DATA_GOVERNANCE          = 'data_governance'
    IT_CHANGE_MANAGEMENT     = 'it_change_management'
    # Legacy / General
    RETAIL_BANKING           = 'retail_banking'
    OPERATIONAL_AUDIT        = 'operational_audit'


# Audit types restricted to audit_head / super_admin
RESTRICTED_AUDIT_TYPES = frozenset({AuditType.HR_AUDIT, AuditType.FINANCE_AUDIT})


def is_restricted_audit_type(audit_type: str) -> bool:
    return audit_type in RESTRICTED_AUDIT_TYPES


class AuditStatus(str, Enum):
    PLANNING   = 'planning'
    FIELDWORK  = 'fieldwork'
    REPORTING  = 'reporting'
    COMPLETED  = 'completed'
    CANCELLED  = 'cancelled'


class RiskLevel(str, Enum):
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    CRITICAL = 'critical'


class FindingSeverity(str, Enum):
    LOW = 'low'
    MEDIUM = 'medium'
    HIGH = 'high'
    CRITICAL = 'critical'


class FindingStatus(str, Enum):
    OPEN = 'open'
    IN_PROGRESS = 'in_progress'
    RESOLVED = 'resolved'
    CLOSED = 'closed'


class ReportStatus(str, Enum):
    DRAFT     = 'draft'
    SUBMITTED = 'submitted'
    APPROVED  = 'approved'
    REJECTED  = 'rejected'


class MeetingType(str, Enum):
    PRE_SCOPING = 'pre_scoping'
    KICKOFF = 'kickoff'
    COMMENTS_DISCUSSION = 'comments_discussion'
    CLOSEOUT = 'closeout'

    @classmethod
    def values(cls) -> list:
        return [m.value for m in cls]


class ApprovalStatus(str, Enum):
    PENDING = 'pending'
    APPROVED = 'approved'
    REJECTED = 'rejected'

    @classmethod
    def values(cls) -> list:
        return [a.value for a in cls]


class AuditStage(str, Enum):
    PRE_SCOPING = 'pre_scoping'
    PRE_ENGAGEMENT = 'pre_engagement'
    DOCUMENT_REQUEST = 'document_request'
    KICKOFF = 'kickoff'
    FIELDWORK = 'fieldwork'
    FINDINGS = 'findings'
    DISCUSSIONS = 'discussions'
    REPORT = 'report'
    ECAP = 'ecap'
    COMPLETED = 'completed'

    @classmethod
    def values(cls) -> list:
        return [s.value for s in cls]


# ── AI Model tier tags ─────────────────────────────────────────────────────────
# Substrings used to detect which tier a model belongs to from its name.
MODEL_TIER_BRAIN_TAG   = '32b'  # Brain   — compliance / risk / reports
MODEL_TIER_ANALYST_TAG = '14b'  # Analyst — document / evidence / anomaly
# No tag needed for the Fast (7b) tier — it is the default fallback.

# Per-tier Ollama request timeouts (seconds).
# Override with OLLAMA_TIMEOUT_BRAIN / _ANALYST / _FAST env vars.
TIMEOUT_MODEL_BRAIN   = int(os.getenv('OLLAMA_TIMEOUT_BRAIN',   '900'))  # 15 min
TIMEOUT_MODEL_ANALYST = int(os.getenv('OLLAMA_TIMEOUT_ANALYST', '480'))  # 8 min
TIMEOUT_MODEL_FAST    = int(os.getenv('OLLAMA_TIMEOUT_FAST',    '180'))  # 3 min


# ── Orchestrator: workflow template IDs ────────────────────────────────────────
class WorkflowTemplate(str, Enum):
    """Static fast-path workflow identifiers."""
    DOC_INGEST      = 'WF-DOC-INGEST-001'
    AUDIT_ISO27001  = 'WF-AUDIT-ISO27001-001'
    AUDIT_PCI_DSS   = 'WF-AUDIT-PCI-DSS-001'
    RISK_ASSESSMENT = 'WF-RISK-ASSESSMENT-001'
    FRAUD_ANOMALY   = 'WF-FRAUD-ANOMALY-001'
    SOC_ANALYSIS    = 'WF-SOC-ANALYSIS-001'
    CONFIG_DRIFT    = 'WF-CONFIG-DRIFT-001'


# ── Orchestrator: registered agent names ───────────────────────────────────────
class AgentName(str, Enum):
    """Keys used in the orchestrator's agent registry."""
    DOCUMENT_PROCESSOR = 'document_processor'
    EVIDENCE_ANALYZER  = 'evidence_analyzer'
    RISK_ASSESSOR      = 'risk_assessor'
    REPORT_GENERATOR   = 'report_generator'
    COMPLIANCE_AUDITOR = 'compliance_auditor'
    ANOMALY_DETECTOR   = 'anomaly_detector'
