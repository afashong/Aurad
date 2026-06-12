"""
Celery configuration factory.
Configures the bare Celery instance from extensions.py with Flask app config.
Called once inside create_app().
"""
import uuid as _uuid
import time as _time
from celery.signals import before_task_publish, task_failure, task_postrun, task_prerun, task_success
from .extensions import celery, correlation_id_ctx


@before_task_publish.connect
def _inject_correlation_id(headers: dict, **_kwargs) -> None:
    """Forward the current request's correlation ID into Celery task headers.

    This fires in the Flask worker thread that calls apply_async(), so
    correlation_id_ctx.current holds the ID set by the before_request hook.
    Worker log lines then carry the same ID as the originating HTTP request.
    """
    cid = getattr(correlation_id_ctx, 'current', None)
    if cid:
        headers['x-correlation-id'] = cid


@task_prerun.connect
def _extract_correlation_id(task, **_kwargs) -> None:
    """Load the forwarded correlation ID on the worker side.

    If no ID was forwarded (e.g. beat-scheduled tasks) a fresh UUID is generated
    so worker logs are always traceable even without an originating request.
    """
    task_headers = getattr(task.request, 'headers', None) or {}
    correlation_id_ctx.current = task_headers.get('x-correlation-id', str(_uuid.uuid4()))
    task.request._aura_started_at = _time.monotonic()
    try:
        from .telemetry import get_metrics
        metrics = get_metrics()
        if 'celery_task_started' in metrics:
            metrics['celery_task_started'].labels(task=task.name).inc()
    except Exception:
        pass


@task_success.connect
def _record_task_success(sender=None, **_kwargs) -> None:
    try:
        from .telemetry import get_metrics
        metrics = get_metrics()
        task_name = getattr(sender, 'name', 'unknown')
        if 'celery_task_succeeded' in metrics:
            metrics['celery_task_succeeded'].labels(task=task_name).inc()
    except Exception:
        pass


@task_failure.connect
def _record_task_failure(sender=None, **_kwargs) -> None:
    try:
        from .telemetry import get_metrics
        metrics = get_metrics()
        task_name = getattr(sender, 'name', 'unknown')
        if 'celery_task_failed' in metrics:
            metrics['celery_task_failed'].labels(task=task_name).inc()
    except Exception:
        pass


@task_postrun.connect
def _record_task_duration(task=None, **_kwargs) -> None:
    try:
        started_at = getattr(task.request, '_aura_started_at', None)
        if started_at is None:
            return
        from .telemetry import get_metrics
        metrics = get_metrics()
        if 'celery_task_duration' in metrics:
            metrics['celery_task_duration'].labels(task=task.name).observe(
                _time.monotonic() - started_at
            )
    except Exception:
        pass


def make_celery(app):
    """Configure the shared celery instance and bind it to the Flask app context."""
    from celery.schedules import crontab

    import os as _os
    # CELERY_WORKER_CONCURRENCY — number of worker child processes.
    # Default: 2, which is intentionally low for this LLM-heavy workload.
    # Each worker holds one Ollama request open for up to 60 minutes, so
    # cpu_count()-based auto-concurrency would exhaust memory quickly.
    # Operators can increase this as hardware allows.
    _concurrency = int(_os.getenv('CELERY_WORKER_CONCURRENCY', '2'))

    celery.conf.update(
        broker_url=app.config['CELERY_BROKER_URL'],
        result_backend=app.config['CELERY_RESULT_BACKEND'],
        task_serializer='json',
        result_serializer='json',
        accept_content=['json'],
        result_expires=86400,           # Results kept in Redis for 24h
        task_track_started=True,        # Exposes STARTED state for polling
        worker_prefetch_multiplier=1,   # One task at a time — right for 5-min LLM jobs
        worker_concurrency=_concurrency,
        broker_connection_retry_on_startup=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_cancel_long_running_tasks_on_connection_loss=True,
        task_routes={
            'workflow_tasks.run_workflow': {'queue': 'heavy'},
            'deadline_tasks.send_deadline_reminders': {'queue': 'default'},
            'document_tasks.retry_failed_webhooks': {'queue': 'default'},
            'notification_tasks.retry_failed_emails': {'queue': 'default'},
            'document_tasks.parse_aderm_document': {'queue': 'default'},
            'document_tasks.process_document_with_agents': {'queue': 'heavy'},
            'forma_cleanup_tasks.cleanup_forma_files': {'queue': 'default'},
            'forma_stale_tasks.fail_stale_forma_jobs': {'queue': 'default'},
            'reconciliation_tasks.reconcile_findings_count': {'queue': 'default'},
            'token_cleanup_tasks.prune_revoked_tokens': {'queue': 'default'},
            'audit_log_prune_tasks.prune_audit_logs': {'queue': 'default'},
            'reminder_tasks.send_document_chase_reminders': {'queue': 'default'},
            'reminder_tasks.send_auditee_document_chase': {'queue': 'default'},
        },
        task_queue_max_priority=10,
        beat_schedule={
            # Daily at 08:00 UTC — check for audits with 7-day or 3-day deadlines
            'deadline-reminders-daily': {
                'task': 'deadline_tasks.send_deadline_reminders',
                'schedule': crontab(hour=8, minute=0),
            },
            # Every 5 minutes — retry failed webhook deliveries
            'webhook-retry-every-5min': {
                'task': 'document_tasks.retry_failed_webhooks',
                'schedule': crontab(minute='*/5'),
            },
            # Every 5 minutes — retry failed outbound email deliveries
            'email-retry-every-5min': {
                'task': 'notification_tasks.retry_failed_emails',
                'schedule': crontab(minute='*/5'),
            },
            # Nightly at 01:00 UTC — delete expired rows from revoked_tokens
            'revoked-token-prune-nightly': {
                'task': 'token_cleanup_tasks.prune_revoked_tokens',
                'schedule': crontab(hour=1, minute=0),
            },
            # Nightly at 02:00 UTC — delete Forma files older than FORMA_FILE_RETENTION_DAYS (default 30)
            'forma-cleanup-nightly': {
                'task': 'forma_cleanup_tasks.cleanup_forma_files',
                'schedule': crontab(hour=2, minute=0),
            },
            # Nightly at 03:00 UTC — reconcile findings_count cached counter
            'reconcile-findings-count-nightly': {
                'task': 'reconciliation_tasks.reconcile_findings_count',
                'schedule': crontab(hour=3, minute=0),
            },
            # Every 15 minutes — mark FormaJobs stuck in processing states as failed.
            # Catches jobs orphaned by worker crashes, OOM kills, or hard time limits.
            'forma-stale-job-check': {
                'task': 'forma_stale_tasks.fail_stale_forma_jobs',
                'schedule': crontab(minute='*/15'),
            },
            # Nightly at 04:00 UTC — prune AuditAccessLog rows older than
            # AUDIT_LOG_RETENTION_DAYS (default 365). Uses the indexed
            # timestamp column so the DELETE is a fast range scan.
            'audit-log-prune-nightly': {
                'task': 'audit_log_prune_tasks.prune_audit_logs',
                'schedule': crontab(hour=4, minute=0),
            },
            # Every 6 hours — auto-chase reminders for missing/overdue documents
            'document-chase-reminders': {
                'task': 'reminder_tasks.send_document_chase_reminders',
                'schedule': crontab(minute=0, hour='*/6'),  # 00:00, 06:00, 12:00, 18:00
            },
            # Daily at 10:00 UTC — follow-up on ADERM pending documents
            'auditee-document-chase': {
                'task': 'reminder_tasks.send_auditee_document_chase',
                'schedule': crontab(hour=10, minute=0),
            },
        },
    )

    class ContextTask(celery.Task):
        """Every task body runs inside a Flask application context."""
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask

    # Initialize OpenTelemetry for Celery workers
    import os
    if os.getenv('OTEL_ENABLED', 'false').lower() == 'true':
        try:
            from .telemetry import init_tracing
            init_tracing(celery=celery)
        except Exception:
            pass  # Tracing is optional, fail silently

    return celery
