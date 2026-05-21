"""
AgentAnalysisResult — persisted output from one Studio agent execution.

One row per agent-per-event. A single trigger event (document uploaded,
audit created, finding raised) can produce multiple rows — one for each
agent that was invoked. The trigger_type + trigger_id pair links all rows
back to the originating event.

This model is intentionally separate from ChatConversation (which stores
RAG query history) and from the hardcoded workflow agents (which use the
Audit.workflow_checkpoint JSON column). It only stores Studio YAML agent
results.
"""
import uuid
from datetime import datetime
from . import db


class AgentAnalysisResult(db.Model):
    __tablename__ = 'agent_analysis_results'

    id = db.Column(db.String(36), primary_key=True,
                   default=lambda: str(uuid.uuid4()))

    # Which agent ran
    agent_id   = db.Column(db.String(64),  nullable=False, index=True)
    agent_name = db.Column(db.String(128), nullable=True)

    # What triggered it
    trigger_type = db.Column(db.String(50),  nullable=False, index=True)
    trigger_id   = db.Column(db.String(36),  nullable=False, index=True)

    # Optional FK to the audit context (nullable — document triggers may
    # not yet be associated with a specific audit).
    audit_id = db.Column(db.String(36), db.ForeignKey('audits.id'),
                         nullable=True, index=True)

    # Execution metadata
    success            = db.Column(db.Boolean,  nullable=False, default=False)
    execution_time_ms  = db.Column(db.Integer,  nullable=True)
    confidence_score   = db.Column(db.Float,    nullable=True)
    error_message      = db.Column(db.Text,     nullable=True)

    # Payload — context summary is truncated to stay within pg column limits
    context_summary  = db.Column(db.Text,  nullable=True)  # first 500 chars of built context
    response_raw     = db.Column(db.Text,  nullable=True)  # full LLM response text
    response_parsed  = db.Column(db.JSON,  nullable=True)  # structured output if format=structured

    # Timestamps
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            'id':              self.id,
            'agentId':         self.agent_id,
            'agentName':       self.agent_name,
            'triggerType':     self.trigger_type,
            'triggerId':       self.trigger_id,
            'auditId':         self.audit_id,
            'success':         self.success,
            'executionTimeMs': self.execution_time_ms,
            'confidenceScore': self.confidence_score,
            'errorMessage':    self.error_message,
            'contextSummary':  self.context_summary,
            'responseRaw':     self.response_raw,
            'responseParsed':  self.response_parsed,
            'createdAt':       self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f'<AgentAnalysisResult agent={self.agent_id!r} '
            f'trigger={self.trigger_type}:{self.trigger_id} '
            f'success={self.success}>'
        )
