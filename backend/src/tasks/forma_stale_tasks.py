"""
Celery beat task — detect and fail stale FormaJobs.

Runs every 15 minutes. Marks jobs that have been stuck in a processing
state ('ai_mapping' or 'generating') for longer than FORMA_STALE_JOB_MINUTES
(default 30 minutes) as 'failed'.

Why jobs get stuck
──────────────────
Both states are set *before* the Celery task that drives them is dispatched.
If the worker is killed mid-task (SIGKILL, OOM, worker lost), or if the task
hits its hard time limit and is aborted, the job row is never updated back to
a terminal state. The user sees a spinner indefinitely with no way to retry.

This task provides the recovery path: once a job is 'failed' the user can
re-trigger AI mapping or re-approve the mapping to generate the ECAP again.

Idempotency
───────────
Re-running the task is safe: jobs already in terminal states are excluded
by the status filter, and the cutoff timestamp prevents fresh jobs from
being incorrectly failed.
"""
import logging
from datetime import datetime, timedelta

from ..extensions import celery

logger = logging.getLogger(__name__)

# States that indicate a Celery task is driving the job.  Any job stuck in
# one of these states past the cutoff is presumed dead.
_PROCESSING_STATES = ('ai_mapping', 'generating')


@celery.task(
    name='forma_stale_tasks.fail_stale_forma_jobs',
    max_retries=0,
)
def fail_stale_forma_jobs():
    """Mark FormaJobs stuck in a processing state as failed."""
    from flask import current_app
    from ..models import db
    from ..models.forma import FormaJob

    timeout_minutes = int(current_app.config.get('FORMA_STALE_JOB_MINUTES', 30))
    cutoff = datetime.utcnow() - timedelta(minutes=timeout_minutes)

    stale = FormaJob.query.filter(
        FormaJob.status.in_(_PROCESSING_STATES),
        FormaJob.updated_at < cutoff,
    ).all()

    if not stale:
        return {'failed': 0}

    failed_count = 0
    for job in stale:
        logger.warning(
            'FormaJob %s stuck in "%s" for >%d min (updated_at=%s) — marking failed',
            job.id, job.status, timeout_minutes, job.updated_at.isoformat(),
        )
        job.status = 'failed'
        job.error = (
            f'Job timed out in state "{job.status}" after {timeout_minutes} minutes. '
            'The worker may have been killed or lost. '
            'Re-trigger AI mapping or re-approve the mapping to retry.'
        )
        failed_count += 1

    try:
        db.session.commit()
    except Exception as exc:
        db.session.rollback()
        logger.error('Could not persist stale FormaJob updates: %s', exc)
        return {'failed': 0, 'error': str(exc)}

    logger.info('Stale FormaJob sweep complete: failed=%d', failed_count)
    return {'failed': failed_count}
