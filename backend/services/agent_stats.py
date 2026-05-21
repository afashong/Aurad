"""
AgentStatsService — tracks and queries per-agent performance metrics.

Persists one rolled-up row per agent_id in the `agent_execution_stats`
table.  Designed to be called after every agent invocation without adding
meaningful latency to the caller.

Concurrency model
─────────────────
record_execution() uses SELECT … FOR UPDATE to serialize concurrent writes
to the same agent row, preventing lost-update races when multiple Celery
workers process requests for the same agent simultaneously.

On the very first execution for an agent, two concurrent callers may both
see no existing row and attempt INSERT simultaneously. The IntegrityError
from the duplicate PK insert is caught, and the losing writer retries as
an UPDATE inside a new transaction.

Usage
─────
    from services.agent_stats import agent_stats_service

    # After an agent finishes:
    agent_stats_service.record_execution(
        agent_id='audit-planner-001',
        success=True,
        execution_time_ms=1430,
        confidence=0.87,
        trigger='iso_27001',
    )

    # Dashboard:
    stats = agent_stats_service.get_agent_stats('audit-planner-001')
    top   = agent_stats_service.get_top_performing_agents(limit=5)
"""
from __future__ import annotations

import logging
import os
import sys
from datetime import datetime
from typing import Any

from sqlalchemy.exc import IntegrityError

# Allow imports relative to the backend src package.
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from src.models import db
from src.models.agent_execution_stats import AgentExecutionStats

logger = logging.getLogger(__name__)


class AgentStatsService:
    """Service for recording and querying agent performance metrics."""

    # ── Public API ──────────────────────────────────────────────────────────

    def record_execution(
        self,
        agent_id: str,
        success: bool,
        execution_time_ms: int | float,
        confidence: float | None = None,
        trigger: str | None = None,
    ) -> bool:
        """
        Record the outcome of one agent execution.

        Args:
            agent_id:          The agent's unique identifier.
            success:           True if the agent returned a usable result.
            execution_time_ms: Wall-clock duration of the execution.
            confidence:        Optional confidence score returned by the agent
                               (0.0 – 1.0).  Pass None if the agent does not
                               produce a confidence score.
            trigger:           Optional trigger value that caused the agent to
                               be invoked (e.g. 'iso_27001', 'fraud_audit').

        Returns:
            True on success, False if the write failed (logged; never raises).
        """
        execution_time_ms = max(0, int(execution_time_ms))

        try:
            return self._upsert(agent_id, success, execution_time_ms, confidence, trigger)
        except Exception:
            logger.exception(
                "AgentStatsService: unexpected error recording execution for '%s'",
                agent_id,
            )
            return False

    def get_agent_stats(self, agent_id: str) -> dict[str, Any] | None:
        """
        Return the performance summary for a single agent.

        Returns the agent's stats dict, or None if no executions have been
        recorded yet.
        """
        row = AgentExecutionStats.query.filter_by(agent_id=agent_id).first()
        if row is None:
            return None
        return row.to_dict()

    def get_all_agent_stats(self) -> list[dict[str, Any]]:
        """
        Return performance summaries for all agents that have been executed,
        ordered by total_executions descending.
        """
        rows = (
            AgentExecutionStats.query
            .order_by(AgentExecutionStats.total_executions.desc())
            .all()
        )
        return [r.to_dict() for r in rows]

    def get_top_performing_agents(self, limit: int = 5) -> list[dict[str, Any]]:
        """
        Return the top *limit* agents ranked by success rate, then by total
        executions as a tiebreaker.

        Only agents with at least one execution are included.

        Ranking in Python (not SQL) keeps the query simple and avoids a
        computed-column ORDER BY that would differ between PostgreSQL and
        SQLite in tests.
        """
        rows = AgentExecutionStats.query.filter(
            AgentExecutionStats.total_executions > 0
        ).all()

        ranked = sorted(
            rows,
            key=lambda r: (r.success_rate, r.total_executions),
            reverse=True,
        )

        return [r.to_dict() for r in ranked[:limit]]

    def reset_agent_stats(self, agent_id: str) -> bool:
        """
        Delete all recorded stats for one agent.

        Intended for use when an agent is removed from the studio so stale
        metrics do not appear in dashboards.  Returns True if a row was
        deleted, False if the agent had no stats.
        """
        row = AgentExecutionStats.query.filter_by(agent_id=agent_id).first()
        if row is None:
            return False
        try:
            db.session.delete(row)
            db.session.commit()
            logger.info("AgentStatsService: reset stats for agent '%s'.", agent_id)
            return True
        except Exception:
            db.session.rollback()
            logger.exception(
                "AgentStatsService: failed to reset stats for agent '%s'.", agent_id
            )
            return False

    # ── Internal helpers ────────────────────────────────────────────────────

    def _upsert(
        self,
        agent_id: str,
        success: bool,
        execution_time_ms: int,
        confidence: float | None,
        trigger: str | None,
    ) -> bool:
        """
        Core upsert with row-level locking.

        Flow:
          1. SELECT … FOR UPDATE on the existing row.
          2a. Row exists  → increment all counters in-place and commit.
          2b. Row missing → INSERT the first row and commit.
          3. If INSERT raises IntegrityError (concurrent first-write race),
             roll back and fall through to _retry_update().
        """
        try:
            row = (
                AgentExecutionStats.query
                .filter_by(agent_id=agent_id)
                .with_for_update()
                .first()
            )

            now = datetime.utcnow()

            if row is None:
                row = AgentExecutionStats(
                    agent_id=agent_id,
                    total_executions=1,
                    successful_executions=1 if success else 0,
                    total_execution_time_ms=execution_time_ms,
                    avg_confidence=confidence,
                    trigger_counts={trigger: 1} if trigger else {},
                    last_used_at=now,
                    created_at=now,
                    updated_at=now,
                )
                db.session.add(row)
            else:
                self._apply_update(row, success, execution_time_ms, confidence, trigger, now)

            db.session.commit()
            return True

        except IntegrityError:
            # Two concurrent workers tried to INSERT the first row — one lost.
            # Roll back and retry as a plain UPDATE.
            db.session.rollback()
            return self._retry_update(agent_id, success, execution_time_ms, confidence, trigger)

        except Exception:
            db.session.rollback()
            raise

    def _retry_update(
        self,
        agent_id: str,
        success: bool,
        execution_time_ms: int,
        confidence: float | None,
        trigger: str | None,
    ) -> bool:
        """
        Fallback UPDATE used after an IntegrityError on the initial INSERT.

        By the time we arrive here, the winning concurrent writer has already
        committed the row, so a fresh SELECT … FOR UPDATE is guaranteed to
        find it.
        """
        try:
            row = (
                AgentExecutionStats.query
                .filter_by(agent_id=agent_id)
                .with_for_update()
                .first()
            )
            if row is None:
                # Should never happen, but guard defensively.
                logger.error(
                    "AgentStatsService: row for '%s' vanished during retry.", agent_id
                )
                return False

            self._apply_update(row, success, execution_time_ms, confidence, trigger, datetime.utcnow())
            db.session.commit()
            return True

        except Exception:
            db.session.rollback()
            raise

    @staticmethod
    def _apply_update(
        row: AgentExecutionStats,
        success: bool,
        execution_time_ms: int,
        confidence: float | None,
        trigger: str | None,
        now: datetime,
    ) -> None:
        """
        Mutate *row* in-place with one execution's worth of data.

        avg_confidence is updated using the running-average formula:
            new_avg = ((old_avg × (n − 1)) + new_value) / n
        where n is the new total_executions count (after increment).
        When old_avg is None (no prior confidence samples), the new value
        becomes the initial average.
        """
        row.total_executions += 1
        if success:
            row.successful_executions += 1
        row.total_execution_time_ms += execution_time_ms

        if confidence is not None:
            if row.avg_confidence is None:
                row.avg_confidence = float(confidence)
            else:
                n = row.total_executions  # already incremented above
                row.avg_confidence = (
                    (row.avg_confidence * (n - 1) + float(confidence)) / n
                )

        if trigger:
            counts = dict(row.trigger_counts or {})
            counts[trigger] = counts.get(trigger, 0) + 1
            row.trigger_counts = counts

        row.last_used_at = now
        row.updated_at   = now


# Module-level singleton — import and use directly:
#   from services.agent_stats import agent_stats_service
agent_stats_service = AgentStatsService()
