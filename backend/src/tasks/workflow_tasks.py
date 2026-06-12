"""
Celery tasks for AURA AI workflow execution.

execute_workflow() is an async coroutine. Celery workers are standard
synchronous Python processes — we bridge with asyncio.run(), which is
safe because each prefork worker process has no existing event loop.

Timeout policy:
  soft_time_limit (3600s) — raises SoftTimeLimitExceeded, allowing graceful
                             cleanup before the hard kill.
  time_limit (3900s)      — SIGKILL if the soft limit is not respected.

Retry policy: no automatic retries for LLM workflows — they are expensive
and idempotent retries risk duplicate agent runs. Failures are recorded in
the result backend for the caller to inspect via /api/workflows/status/<id>.
"""
import asyncio
import json
import logging
from celery.exceptions import SoftTimeLimitExceeded
from ..extensions import celery
from ..constants import UserRole
from ..services.circuit_breaker import OllamaCircuitBreaker

# TTL for the idempotency record in Redis (24 hours).
# If a workflow for the same (audit_id, workflow_type) is retried within this
# window and the previous run already succeeded, the cached result is returned
# immediately without replaying the full agent chain.
_IDEMPOTENCY_TTL = 86_400

logger = logging.getLogger(__name__)

# Workflow time limits (seconds). LLM chains can take 30–60 min for heavy workflows.
WORKFLOW_SOFT_LIMIT = int(3600)  # 60 min — graceful shutdown signal
WORKFLOW_HARD_LIMIT = int(3900)  # 65 min — SIGKILL


@celery.task(
    bind=True,
    name='workflow_tasks.run_workflow',
    max_retries=2,
    acks_late=True,
    reject_on_worker_lost=True,
    track_started=True,
    soft_time_limit=WORKFLOW_SOFT_LIMIT,
    time_limit=WORKFLOW_HARD_LIMIT,
)
def run_workflow_task(
    self,
    workflow_type: str,
    payload: dict,
    audit_id: str = None,
    created_by: str = None,
    dispatched_role: str = None,
) -> dict:
    """
    Execute an AURA multi-agent workflow asynchronously.

    The result dict is stored in Redis under the task ID and can be
    retrieved via GET /api/workflows/status/<task_id>.

    workflow_type can be:
      - A known template ID (e.g. "WF-AUDIT-ISO27001-001") — uses static fast path
      - "auto" — Workflow Bot (7b) plans the steps from payload["task_description"]
      - Any other string — falls back to LLM planning
    """
    from flask import current_app
    from ..agents.orchestrator import AgentOrchestrator
    from .task_auth import check_task_user

    # Verify the dispatching user is still active before spending LLM compute
    if created_by:
        user = check_task_user(
            user_id=created_by,
            dispatched_role=dispatched_role,
        )
        if user is None:
            return {
                'success': False,
                'error': 'Task aborted: dispatching user is no longer active or authorized.',
                'workflow_type': workflow_type,
                'audit_id': audit_id,
            }

    ollama_url = current_app.config.get('OLLAMA_API_URL', 'http://localhost:11434')
    cb = OllamaCircuitBreaker.from_app(current_app._get_current_object())

    # ── Idempotency guard ─────────────────────────────────────────────────────
    # On retry the task gets a new task_id but the same (audit_id, workflow_type).
    # If a previous attempt already succeeded, return the cached result instead
    # of replaying the full agent chain and risk writing duplicate findings/reports.
    import redis as _redis_mod
    _r = _redis_mod.Redis.from_url(current_app.config['CELERY_RESULT_BACKEND'], decode_responses=True)
    idem_key = f'aura:workflow:done:{audit_id}:{workflow_type}' if audit_id else None

    if idem_key:
        _cached = _r.get(idem_key)
        if _cached:
            try:
                _result = json.loads(_cached)
                logger.info(
                    'Workflow %s / audit %s already completed — returning cached result '
                    '(idempotency guard, retry %d)',
                    workflow_type, audit_id, self.request.retries,
                )
                return _result
            except (json.JSONDecodeError, TypeError):
                # Corrupt entry — delete it and proceed with a fresh run
                _r.delete(idem_key)

    # ── Circuit breaker guard ─────────────────────────────────────────────────
    # Fast-fail without hitting Ollama if the circuit is OPEN.  This prevents
    # a sustained Ollama outage from filling the heavy queue with timeout-blocked
    # tasks and continuously hammering Redis with retry bookkeeping.
    if not cb.allow_request():
        cb_status = cb.status_dict()
        logger.warning(
            'Workflow %s fast-failed: Ollama circuit breaker is %s '
            '(%d failures, reopens in %ds)',
            workflow_type,
            cb_status['state'],
            cb_status['failure_count'],
            cb_status.get('reopen_in_seconds', 0),
        )
        return {
            'success': False,
            'workflow_type': workflow_type,
            'audit_id': audit_id,
            'error': (
                f"Ollama is currently unavailable (circuit breaker {cb_status['state']}). "
                f"The system will retry automatically in "
                f"{cb_status.get('reopen_in_seconds', cb.cooldown)}s."
            ),
            'circuit_breaker': cb_status,
        }

    try:
        self.update_state(
            state='STARTED',
            meta={
                'workflow_type': workflow_type,
                'audit_id': audit_id,
                'status': 'running',
            }
        )

        orchestrator = AgentOrchestrator(ollama_url=ollama_url)
        result = asyncio.run(
            orchestrator.execute_workflow(
                workflow_type=workflow_type,
                initial_payload=payload,
                audit_id=audit_id,
                created_by=created_by
            )
        )
        cb.record_success()

        # Write idempotency record — future retries of the same workflow for
        # this audit will return this result instead of re-running the agents.
        if idem_key:
            try:
                _r.setex(idem_key, _IDEMPOTENCY_TTL, json.dumps(result))
            except Exception as _e:
                logger.warning('Failed to write idempotency record for %s/%s: %s',
                               workflow_type, audit_id, _e)

        if created_by:
            try:
                from ..services.email_service import EmailService
                EmailService.send_workflow_complete(
                    audit_id=audit_id,
                    workflow_type=workflow_type,
                    created_by_id=created_by,
                    success=True,
                )
            except Exception as _e:
                logger.warning('Workflow completion email failed (%s): %s', workflow_type, _e)

        # Push WebSocket notification
        try:
            from ..api.websocket import push_event
            push_event('workflow_complete', {
                'workflow_type': workflow_type,
                'audit_id': audit_id,
                'success': True,
                'completed_at': __import__('datetime').datetime.utcnow().isoformat(),
            }, user_id=created_by, role=UserRole.AUDIT_HEAD)
        except Exception as _e:
            logger.warning('Workflow WebSocket push failed (%s): %s', workflow_type, _e)

        return result

    except SoftTimeLimitExceeded:
        logger.error(f"Workflow task exceeded soft time limit: {workflow_type}")
        error_msg = 'Workflow timed out after 60 minutes. The LLM may be overloaded or a step stalled.'
        if created_by:
            try:
                from ..services.email_service import EmailService
                EmailService.send_workflow_complete(
                    audit_id=audit_id,
                    workflow_type=workflow_type,
                    created_by_id=created_by,
                    success=False,
                    error=error_msg,
                )
            except Exception as _e:
                logger.warning('Workflow timeout email failed (%s): %s', workflow_type, _e)
        try:
            from ..api.websocket import push_event
            push_event('workflow_complete', {
                'workflow_type': workflow_type,
                'audit_id': audit_id,
                'success': False,
                'error': error_msg,
                'completed_at': __import__('datetime').datetime.utcnow().isoformat(),
            }, user_id=created_by, role=UserRole.AUDIT_HEAD)
        except Exception as _e:
            logger.warning('Workflow timeout WebSocket push failed (%s): %s', workflow_type, _e)
        return {
            'success': False,
            'workflow': workflow_type,
            'audit_id': audit_id,
            'error': error_msg,
        }

    except Exception as exc:
        logger.exception(f"Workflow task failed: {workflow_type}")
        # Retry on transient LLM/connection errors (not business logic failures)
        err_str = str(exc).lower()
        is_transient = any(k in err_str for k in ('llm service unavailable', 'connection', 'timeout', 'refused'))
        if is_transient:
            cb.record_failure()   # count towards circuit breaker threshold
        if is_transient and self.request.retries < self.max_retries:
            logger.warning(f"Transient error on workflow {workflow_type}, retry {self.request.retries + 1}/{self.max_retries}: {exc}")
            raise self.retry(exc=exc, countdown=30 * (self.request.retries + 1))
        if created_by:
            try:
                from ..services.email_service import EmailService
                EmailService.send_workflow_complete(
                    audit_id=audit_id,
                    workflow_type=workflow_type,
                    created_by_id=created_by,
                    success=False,
                    error=str(exc),
                )
            except Exception as _e:
                logger.warning('Workflow failure email failed (%s): %s', workflow_type, _e)
        try:
            from ..api.websocket import push_event
            push_event('workflow_complete', {
                'workflow_type': workflow_type,
                'audit_id': audit_id,
                'success': False,
                'error': str(exc),
                'completed_at': __import__('datetime').datetime.utcnow().isoformat(),
            }, user_id=created_by, role=UserRole.AUDIT_HEAD)
        except Exception as _e:
            logger.warning('Workflow failure WebSocket push failed (%s): %s', workflow_type, _e)
        return {
            'success': False,
            'workflow': workflow_type,
            'audit_id': audit_id,
            'error': str(exc),
        }
