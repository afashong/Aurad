"""
Celery beat task — reconcile denormalized audit counters.

Runs nightly at 03:00 UTC. Compares findings_count (cached integer on
Audit) against the authoritative SELECT COUNT(*) from the findings table.
Any audit whose cached value differs from the live count is corrected in a
single batched UPDATE.

Why a separate task instead of relying on the increment/decrement code:
  Manual DB operations, bulk deletes, failed mid-transaction increments,
  and future migrations can all cause drift.  The nightly sweep is the
  safety net — the increment/decrement code is the fast path.
"""
import logging

from ..extensions import celery

logger = logging.getLogger(__name__)


@celery.task(
    name='reconciliation_tasks.reconcile_findings_count',
    max_retries=0,
)
def reconcile_findings_count():
    """
    Batch-reconcile findings_count on all Audit rows.

    Returns a summary dict: how many audits were examined and how many
    had drifted values corrected.
    """
    from sqlalchemy import func
    from ..models import Audit, db
    from ..models.finding import Finding

    # Single query: live count per audit_id
    live_counts: dict[str, int] = dict(
        db.session.query(Finding.audit_id, func.count(Finding.id))
        .group_by(Finding.audit_id)
        .all()
    )

    total = 0
    drifted = 0

    for audit in Audit.query.yield_per(500):
        total += 1
        actual = live_counts.get(audit.id, 0)
        if (audit.findings_count or 0) != actual:
            logger.warning(
                'findings_count drift: audit=%s cached=%s actual=%s — correcting',
                audit.audit_code, audit.findings_count, actual,
            )
            audit.findings_count = actual
            drifted += 1

    if drifted:
        db.session.commit()

    logger.info(
        'findings_count reconciliation: audits_examined=%d drifted=%d',
        total, drifted,
    )
    return {'audits_examined': total, 'drifted': drifted}
