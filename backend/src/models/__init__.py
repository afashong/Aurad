from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from .user import User
from .role_permission import RolePermission, invalidate_permission_cache
from .audit import Audit
from .audit_access_log import AuditAccessLog
from .document import Document
from .report import Report
from .report_template import ReportTemplate
from .revoked_token import RevokedToken
from .login_otp import LoginOtp
from .finding import Finding
from .audit_category import AuditCategory
from .system_config import SystemConfig
from .webhook_delivery_log import WebhookDeliveryLog
from .email_delivery_log import EmailDeliveryLog
from .prerat_sync import PreRatSync
from .audit_plan import AuditPlan, AuditorCapacity
from .forma import FormaJob, ECAP_COLUMNS
from .meeting import Meeting, Approval
from .evidence import Evidence
from .phase5 import TemplateVersion, DocumentRequest, RiskScore
from .chat_conversation import ChatConversation
from .agent_execution_stats import AgentExecutionStats
from .agent_analysis_result import AgentAnalysisResult
from .agent_execution_log import AgentExecutionLog
from .ai_analysis import AiAnalysis
from .documentation_page import DocumentationPage

__all__ = [
    'db', 'User', 'RolePermission', 'invalidate_permission_cache', 'Audit',
    'AuditAccessLog', 'Document', 'Report', 'ReportTemplate', 'RevokedToken', 'LoginOtp',
    'Finding', 'AuditCategory', 'SystemConfig', 'WebhookDeliveryLog', 'EmailDeliveryLog',
    'PreRatSync', 'AuditPlan', 'AuditorCapacity', 'FormaJob', 'ECAP_COLUMNS',
    'Meeting', 'Approval', 'Evidence', 'TemplateVersion', 'DocumentRequest', 'RiskScore',
    'ChatConversation', 'AgentExecutionStats', 'AgentAnalysisResult',
    'AgentExecutionLog', 'AiAnalysis', 'DocumentationPage',
]
