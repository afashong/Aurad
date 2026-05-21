"""
Celery tasks for PreRat assessment sync processing.

When PreRat POSTs a sync payload to AURA, the webhook handler creates a
PreRatSync record and immediately queues this task. The task:

  1. Extracts top_risks from the payload.
  2. Formats them into a human-readable scope string.
  3. Patches Audit.scope with the new risk summary.
  4. Marks the PreRatSync record as processed.

Retry policy: up to 3 attempts with exponential backoff.
"""
import logging
from datetime import datetime

from ..extensions import celery

logger = logging.getLogger(__name__)


@celery.task(
    bind=True,
    name='prerat_tasks.process_sync',
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
)
def process_prerat_sync(self, sync_id: str) -> dict:
    """
    Process an inbound PreRat assessment sync record.

    Args:
        sync_id: UUID of the PreRatSync row to process.

    Returns:
        dict with keys: success, sync_id, audit_id, risks_applied
    """
    # Import inside task to avoid circular imports at module load time
    from ..models import db, PreRatSync, Audit

    try:
        sync = db.session.get(PreRatSync, sync_id)
        if not sync:
            logger.error('PreRatSync %s not found', sync_id)
            return {'success': False, 'error': f'Sync record {sync_id} not found'}

        if sync.processed:
            logger.info('PreRatSync %s already processed — skipping', sync_id)
            return {'success': True, 'sync_id': sync_id, 'skipped': True}

        audit = db.session.get(Audit, sync.audit_id)
        if not audit:
            raise ValueError(f'Audit {sync.audit_id} not found')

        # Build scope text from top_risks
        top_risks = sync.top_risks or []
        scope_lines = []

        if sync.risk_score is not None:
            scope_lines.append(f'PreRat Risk Score: {sync.risk_score:.1f}')

        if top_risks:
            scope_lines.append('Top Risk Areas (from PreRat assessment):')
            for i, risk in enumerate(top_risks[:10], 1):  # cap at 10
                area = risk.get('area', 'Unknown')
                level = risk.get('level', '')
                desc = risk.get('description', '')
                line = f'  {i}. {area}'
                if level:
                    line += f' [{level}]'
                if desc:
                    line += f' — {desc}'
                scope_lines.append(line)

        if sync.recommendations:
            scope_lines.append('Recommendations:')
            for rec in sync.recommendations[:5]:  # cap at 5
                scope_lines.append(f'  • {rec}')

        new_scope_block = '\n'.join(scope_lines)

        # Prepend the PreRat block to any existing scope text
        if audit.scope:
            audit.scope = f'{new_scope_block}\n\n---\n{audit.scope}'
        else:
            audit.scope = new_scope_block

        # Mark sync record as processed
        sync.processed = True
        sync.processed_at = datetime.utcnow()

        db.session.commit()

        logger.info(
            'PreRatSync %s processed — %d risks applied to audit %s',
            sync_id, len(top_risks), sync.audit_id,
        )
        return {
            'success': True,
            'sync_id': sync_id,
            'audit_id': sync.audit_id,
            'risks_applied': len(top_risks),
        }

    except Exception as exc:
        db.session.rollback()
        logger.error('PreRatSync %s processing failed: %s', sync_id, exc)

        # Record error on the sync row (best-effort — may fail if session is broken)
        try:
            from ..models import db as _db, PreRatSync as _PS
            _sync = _db.session.get(_PS, sync_id)
            if _sync:
                _sync.error = str(exc)
                _db.session.commit()
        except Exception:
            pass

        raise self.retry(exc=exc)
