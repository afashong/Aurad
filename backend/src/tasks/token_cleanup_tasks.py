"""
Celery beat task — prune expired rows from revoked_tokens.

Runs nightly at 01:00 UTC. Deletes every row whose expires_at is in the
past — these tokens could not be used again regardless of whether they are
in the table (they would fail JWT expiry validation first), so they are
pure clutter.

Size estimate without this task:
  100 logouts/day × 365 days = 36 500 rows/year
  Every auth request does a SELECT on this table to check JTI revocation.
  An unbounded table degrades auth latency over time.

The expires_at column is indexed (migration k8l9m0n1o2p3), so the DELETE
is a single index range scan, not a full table scan.
"""
import logging
from datetime import datetime

from ..extensions import celery

logger = logging.getLogger(__name__)


@celery.task(
    name='token_cleanup_tasks.prune_revoked_tokens',
    max_retries=0,
)
def prune_revoked_tokens():
    """Delete all RevokedToken rows whose token lifetime has already expired."""
    from ..models import db
    from ..models.revoked_token import RevokedToken

    now = datetime.utcnow()
    deleted = (
        db.session.query(RevokedToken)
        .filter(RevokedToken.expires_at < now)
        .delete(synchronize_session=False)
    )
    db.session.commit()

    logger.info('Revoked token pruning: deleted=%d rows', deleted)
    return {'deleted': deleted}
