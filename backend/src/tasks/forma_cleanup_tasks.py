"""
Celery beat task — Forma upload directory cleanup.

Runs nightly at 02:00 UTC. Deletes source and output files older than
FORMA_FILE_RETENTION_DAYS from FORMA_UPLOAD_DIR, nulls out the stored
paths on the FormaJob record, and sets status → 'archived'.

Why 'archived' not 'deleted':
  The FormaJob row is kept as an audit trail (who ran the job, when, what
  template, which recipients). Only the on-disk files are removed.

Sensitive data note:
  ECAP Excel files contain exception data (audit findings). The retention
  period must be as short as operational needs allow. Configure with the
  FORMA_FILE_RETENTION_DAYS env var (default 30).

Idempotency:
  Re-running the task is safe: files already deleted are skipped, jobs
  already marked 'archived' are excluded by the status filter.
"""
import logging
import os
from datetime import datetime, timedelta

from ..extensions import celery

logger = logging.getLogger(__name__)


@celery.task(
    name='forma_cleanup_tasks.cleanup_forma_files',
    max_retries=0,
)
def cleanup_forma_files():
    """
    Delete Forma files older than FORMA_FILE_RETENTION_DAYS and archive their DB records.
    """
    from flask import current_app
    from ..models import db
    from ..models.forma import FormaJob

    upload_dir = current_app.config.get('FORMA_UPLOAD_DIR', '/app/uploads/forma')
    retention_days = int(current_app.config.get('FORMA_FILE_RETENTION_DAYS', 30))
    cutoff = datetime.utcnow() - timedelta(days=retention_days)

    logger.info(
        'Forma cleanup: retention=%d days, cutoff=%s, upload_dir=%s',
        retention_days, cutoff.date().isoformat(), upload_dir,
    )

    if not os.path.isdir(upload_dir):
        logger.info('Forma upload dir %s does not exist — nothing to clean', upload_dir)
        return {'deleted_files': 0, 'archived_jobs': 0}

    deleted_files = 0
    archived_jobs = 0

    # ── 1. Archive stale DB records and delete their on-disk files ─────────────
    stale_jobs = FormaJob.query.filter(
        FormaJob.created_at < cutoff,
        FormaJob.status.in_(['ready', 'emailed']),
    ).all()

    for job in stale_jobs:
        for attr in ('output_path', 'source_path'):
            rel = getattr(job, attr, None)
            if not rel:
                continue
            # source_path / output_path store relative filenames — resolve here
            path = os.path.join(upload_dir, rel)
            if os.path.isfile(path):
                try:
                    os.remove(path)
                    deleted_files += 1
                    logger.debug('Deleted forma file: %s', path)
                except OSError as exc:
                    logger.warning('Could not delete forma file %s: %s', path, exc)

        # Null out stored paths so old file references can't be served
        job.output_path = None
        job.source_path = None
        job.status = 'archived'
        archived_jobs += 1

    db.session.commit()

    # ── 2. Sweep orphaned files not linked to any DB record ────────────────────
    # Build a set of filenames that are still referenced by live (non-archived) jobs
    live_filenames: set[str] = set()
    for job in FormaJob.query.filter(FormaJob.status != 'archived').all():
        for path in (job.output_path, job.source_path):
            if path:
                live_filenames.add(os.path.basename(path))

    try:
        for fname in os.listdir(upload_dir):
            fpath = os.path.join(upload_dir, fname)
            if not os.path.isfile(fpath):
                continue
            if fname in live_filenames:
                continue  # still referenced — leave it
            try:
                mtime = os.path.getmtime(fpath)
                age = datetime.utcnow() - datetime.utcfromtimestamp(mtime)
                if age > timedelta(days=retention_days):
                    os.remove(fpath)
                    deleted_files += 1
                    logger.debug('Deleted orphaned forma file: %s', fpath)
            except OSError as exc:
                logger.warning('Could not process orphaned file %s: %s', fpath, exc)
    except OSError as exc:
        logger.error('Could not list forma upload dir %s: %s', upload_dir, exc)

    logger.info(
        'Forma cleanup complete: %d files deleted, %d jobs archived (retention=%d days)',
        deleted_files, archived_jobs, retention_days,
    )
    return {'deleted_files': deleted_files, 'archived_jobs': archived_jobs}
