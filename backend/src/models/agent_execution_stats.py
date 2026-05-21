"""
AgentExecutionStats — rolled-up performance counters per agent.

One row per agent_id.  Written by AgentStatsService.record_execution()
after every agent invocation and read by dashboard/reporting endpoints.

Design notes
────────────
• agent_id is the PRIMARY KEY — agents are YAML files, not DB rows, so
  there is intentionally no foreign-key constraint to another table.

• avg_confidence stores the running average.  The update formula is:
      new_avg = ((old_avg × (total_executions − 1)) + new_value) / total_executions
  computed in Python after incrementing total_executions, so the stored
  value is always current without needing a separate sum column.

• trigger_counts is a JSON object {trigger_string: int} that accumulates
  how many times each trigger value caused this agent to be invoked.
  Most-common triggers are derived at read time by sorting the dict.

• failure_count is a derived property: total_executions − successful_executions.
  Not stored as a column to eliminate the risk of those three values
  drifting out of sync.
"""

from datetime import datetime
from . import db


class AgentExecutionStats(db.Model):
    __tablename__ = 'agent_execution_stats'

    # agent_id as PK — one row per agent, no FK (agents live on disk)
    agent_id = db.Column(db.String(64), primary_key=True)

    # Counters — incremented atomically inside a row-level lock
    total_executions      = db.Column(db.Integer,    nullable=False, default=0)
    successful_executions = db.Column(db.Integer,    nullable=False, default=0)

    # Timing — accumulated total; avg computed at read time
    total_execution_time_ms = db.Column(db.BigInteger, nullable=False, default=0)

    # Confidence — running average; see module docstring for update formula
    avg_confidence = db.Column(db.Float, nullable=True)

    # Trigger frequency — {trigger_string: int}
    trigger_counts = db.Column(db.JSON, nullable=False, default=dict)

    # Timestamps
    last_used_at = db.Column(db.DateTime, nullable=True)
    created_at   = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at   = db.Column(db.DateTime, nullable=False, default=datetime.utcnow,
                             onupdate=datetime.utcnow)

    # ── Derived properties ──────────────────────────────────────────────────

    @property
    def failure_count(self) -> int:
        return self.total_executions - self.successful_executions

    @property
    def success_rate(self) -> float:
        """Percentage of executions that succeeded (0.0 – 100.0)."""
        if self.total_executions == 0:
            return 0.0
        return round(self.successful_executions / self.total_executions * 100, 2)

    @property
    def avg_execution_time_ms(self) -> float:
        if self.total_executions == 0:
            return 0.0
        return round(self.total_execution_time_ms / self.total_executions, 2)

    @property
    def most_common_triggers(self) -> list[dict]:
        """Top 5 triggers by invocation count, descending."""
        counts = self.trigger_counts or {}
        sorted_triggers = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)
        return [{'trigger': t, 'count': c} for t, c in sorted_triggers[:5]]

    # ── Serialisation ───────────────────────────────────────────────────────

    def to_dict(self) -> dict:
        return {
            'agentId':            self.agent_id,
            'totalExecutions':    self.total_executions,
            'successfulExecutions': self.successful_executions,
            'failureCount':       self.failure_count,
            'successRate':        self.success_rate,
            'avgExecutionTimeMs': self.avg_execution_time_ms,
            'avgConfidence':      round(self.avg_confidence, 4) if self.avg_confidence is not None else None,
            'mostCommonTriggers': self.most_common_triggers,
            'lastUsedAt':         self.last_used_at.isoformat() if self.last_used_at else None,
            'createdAt':          self.created_at.isoformat() if self.created_at else None,
            'updatedAt':          self.updated_at.isoformat() if self.updated_at else None,
        }

    def __repr__(self) -> str:
        return (
            f'<AgentExecutionStats agent={self.agent_id!r} '
            f'executions={self.total_executions} '
            f'success_rate={self.success_rate}%>'
        )
