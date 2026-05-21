import uuid
from datetime import datetime
from . import db


class AgentExecutionLog(db.Model):
    __tablename__ = 'agent_execution_logs'

    id = db.Column(db.String(36), primary_key=True,
                   default=lambda: str(uuid.uuid4()))

    agent_id     = db.Column(db.String(100), nullable=False, index=True)
    trigger_type = db.Column(db.String(50),  nullable=True,  index=True)
    trigger_value = db.Column(db.String(255), nullable=True)

    # Full context payload sent to the agent and raw/parsed response back
    input_data  = db.Column(db.JSON, nullable=True)
    output_data = db.Column(db.JSON, nullable=True)

    success           = db.Column(db.Boolean, nullable=False, default=False, index=True)
    error_message     = db.Column(db.Text,    nullable=True)
    execution_time_ms = db.Column(db.Integer, nullable=False)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    def to_dict(self) -> dict:
        return {
            'id':              self.id,
            'agentId':         self.agent_id,
            'triggerType':     self.trigger_type,
            'triggerValue':    self.trigger_value,
            'inputData':       self.input_data,
            'outputData':      self.output_data,
            'success':         self.success,
            'errorMessage':    self.error_message,
            'executionTimeMs': self.execution_time_ms,
            'createdAt':       self.created_at.isoformat() if self.created_at else None,
        }

    def __repr__(self) -> str:
        return (
            f'<AgentExecutionLog agent={self.agent_id!r} '
            f'trigger={self.trigger_type}:{self.trigger_value!r} '
            f'success={self.success} time={self.execution_time_ms}ms>'
        )
