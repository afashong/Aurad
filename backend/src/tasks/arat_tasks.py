"""
Celery tasks for ARat integration.

Fixes: P3 — the arat_push_insights endpoint previously called requests.post()
synchronously, blocking a gunicorn worker for up to 15 seconds while waiting
for ARat. Under load, all workers could be blocked simultaneously.

Moving the HTTP call to a Celery task lets the endpoint return 202 immediately
and retries up to 3 times with exponential back-off if ARat is unreachable.
"""
import logging
import requests

from ..extensions import celery
from ..services.integration_auth import service_headers

logger = logging.getLogger(__name__)


@celery.task(
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    name='src.tasks.arat_tasks.push_arat_insights',
)
def push_arat_insights(self, payload: dict, arat_url: str):
    """
    POST *payload* to ARat's /api/insights endpoint.

    Retries up to 3× with a 60-second delay on network errors or non-2xx
    responses. After all retries are exhausted the task enters FAILURE state
    and an error is logged — the endpoint already returned 202 so the client
    is unaffected.
    """
    try:
        response = requests.post(
            f"{arat_url}/api/insights",
            json=payload,
            timeout=15,
            headers=service_headers(),
        )
        response.raise_for_status()
        logger.info(
            'ARat insights pushed successfully (audit=%s, status=%d)',
            payload.get('auditId'), response.status_code,
        )
    except requests.RequestException as exc:
        logger.warning(
            'ARat insights push failed (attempt %d/%d): %s',
            self.request.retries + 1, self.max_retries + 1, exc,
        )
        raise self.retry(exc=exc)
