"""
Celery tasks for ADERM document parsing.

Flow:
  ADERM webhook fires → Document record created (status='approved')
    → if audit.auto_parse_documents: parse_aderm_document.delay(doc_id)
    → else: email notification sent, auditor triggers on-demand via POST /api/documents/:id/parse

parse_aderm_document:
  1. Downloads document bytes from external_url (service-to-service, no SSO needed)
  2. Extracts text via pdfplumber (PDF) or python-docx (DOCX) or raw read (TXT)
  3. Stores extracted text in doc_metadata['parsedText']
  4. Emits a websocket event so the dashboard updates live
  5. Sets document.status='parsed', document.parsed_at=now()

Retry policy: 3 attempts with 60s back-off — transient network/download failures.
Hard time limit: 5 min (documents are typically ≤50 MB).
"""
import asyncio
import logging
from datetime import datetime
from celery import Task
from celery.exceptions import SoftTimeLimitExceeded

import os
from ..extensions import celery
from ..models import db, Document, Audit, User, WebhookDeliveryLog
from ..services.url_security import validate_public_https_url

logger = logging.getLogger(__name__)

PARSE_SOFT_LIMIT = 270   # 4.5 min
PARSE_HARD_LIMIT = 300   # 5 min
MAX_REMOTE_DOCUMENT_BYTES = 50 * 1024 * 1024


def _download_bytes(url: str, timeout: int = 60) -> bytes:
    """
    Download document bytes from a URL. Uses streaming for large files.
    Raises on HTTP error.
    """
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    
    validate_public_https_url(url, label='document_url')

    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount('https://', adapter)
    
    response = session.get(url, timeout=timeout, stream=True, allow_redirects=False)
    response.raise_for_status()

    if 300 <= response.status_code < 400:
        raise ValueError('document_url redirects are not allowed')

    content_length = response.headers.get('Content-Length')
    if content_length and int(content_length) > MAX_REMOTE_DOCUMENT_BYTES:
        raise ValueError('Remote document is too large')
    
    chunks = []
    total = 0
    for chunk in response.iter_content(chunk_size=8192):
        if chunk:
            total += len(chunk)
            if total > MAX_REMOTE_DOCUMENT_BYTES:
                raise ValueError('Remote document is too large')
            chunks.append(chunk)
    
    return b''.join(chunks)


def _extract_text(data: bytes, mime_type: str, filename: str) -> str:
    """
    Extract plain text from document bytes.
    Supports PDF, DOCX, and plain text fallback.
    """
    name_lower = filename.lower()

    if mime_type == 'application/pdf' or name_lower.endswith('.pdf'):
        import io
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text_parts.append(t)
        return '\n'.join(text_parts)

    if (mime_type in ('application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                      'application/msword')
            or name_lower.endswith('.docx') or name_lower.endswith('.doc')):
        import io
        from docx import Document as DocxDocument
        doc = DocxDocument(io.BytesIO(data))
        return '\n'.join(p.text for p in doc.paragraphs if p.text.strip())

    # Plain text fallback (txt, csv, xml, etc.)
    try:
        return data.decode('utf-8', errors='replace')
    except Exception:
        return ''


def _emit_parse_event(audit_id: str, document_id: str, status: str):
    """Push a websocket event so the AURA dashboard updates without a page refresh."""
    try:
        from ..api.websocket import push_event
        push_event('document_parsed', {
            'auditId': audit_id,
            'documentId': document_id,
            'status': status,
        })
    except Exception as exc:
        logger.warning('websocket push failed: %s', exc)


@celery.task(
    bind=True,
    name='document_tasks.parse_aderm_document',
    max_retries=3,
    default_retry_delay=60,
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=PARSE_SOFT_LIMIT,
    time_limit=PARSE_HARD_LIMIT,
)
def parse_aderm_document(self: Task, document_id: str, audit_id: str) -> dict:
    """
    Download and parse an ADERM-approved document, then store extracted text.

    Args:
        document_id: UUID of the Document record
        audit_id:    UUID of the parent Audit (for websocket routing)

    Returns:
        dict with success, characterCount, and any error
    """

    logger.info('Parsing ADERM document %s for audit %s', document_id, audit_id)

    try:
        doc = db.session.get(Document, document_id)
        if not doc:
            return {'success': False, 'error': 'Document not found'}

        if not doc.external_url:
            doc.status = 'failed'
            doc.doc_metadata = {**(doc.doc_metadata or {}), 'parseError': 'No external_url set'}
            db.session.commit()
            return {'success': False, 'error': 'No external_url on document'}

        # Download with retry on transient failures
        try:
            raw_bytes = _download_bytes(doc.external_url)
        except Exception as download_exc:
            logger.warning('Download failed for doc %s: %s', document_id, download_exc)
            raise self.retry(exc=download_exc)

        # Extract text
        mime = doc.mime_type or ''
        filename = doc.original_filename or doc.filename or ''
        extracted_text = _extract_text(raw_bytes, mime, filename)

        char_count = len(extracted_text)
        logger.info('Extracted %d chars from document %s', char_count, document_id)

        # Persist results
        doc.status = 'parsed'
        doc.parsed_at = datetime.utcnow()
        doc.doc_metadata = {
            **(doc.doc_metadata or {}),
            'parsedText': extracted_text[:50_000],   # cap stored text at 50k chars
            'charCount': char_count,
            'parseSource': 'aderm_webhook',
        }
        db.session.commit()

        _emit_parse_event(audit_id, document_id, 'parsed')

        # Fire classification as a follow-on task (best-effort — parse success is not blocked)
        classify_aderm_document.delay(document_id, audit_id)

        return {'success': True, 'documentId': document_id, 'charCount': char_count}

    except SoftTimeLimitExceeded:
        logger.error('parse_aderm_document soft time limit exceeded for doc %s', document_id)
        try:
            doc = db.session.get(Document, document_id)
            if doc:
                doc.status = 'failed'
                doc.doc_metadata = {**(doc.doc_metadata or {}), 'parseError': 'Task timed out'}
                db.session.commit()
        except Exception:
            pass
        _emit_parse_event(audit_id, document_id, 'failed')
        return {'success': False, 'error': 'Task timed out'}

    except self.MaxRetriesExceededError:
        try:
            doc = db.session.get(Document, document_id)
            if doc:
                doc.status = 'failed'
                doc.doc_metadata = {**(doc.doc_metadata or {}), 'parseError': 'Max retries exceeded'}
                db.session.commit()
        except Exception:
            pass
        _emit_parse_event(audit_id, document_id, 'failed')
        return {'success': False, 'error': 'Max retries exceeded'}

    except Exception as exc:
        logger.exception('Unexpected error parsing document %s', document_id)
        try:
            doc = db.session.get(Document, document_id)
            if doc:
                doc.status = 'failed'
                doc.doc_metadata = {**(doc.doc_metadata or {}), 'parseError': str(exc)}
                db.session.commit()
        except Exception:
            pass
        _emit_parse_event(audit_id, document_id, 'failed')
        raise


# ---------------------------------------------------------------------------
# Document classification task (AI-powered metadata extraction)
# ---------------------------------------------------------------------------

_CLASSIFY_PROMPT_TEMPLATE = """\
You are an internal audit document classifier for a bank. Analyse the following document \
excerpt and return ONLY a valid JSON object with these exact fields:

{{
  "documentType": "<one of: policy | procedure | evidence | report | correspondence | \
financial_statement | audit_program | risk_register | other>",
  "title": "<inferred document title or null>",
  "documentDate": "<YYYY-MM-DD if identifiable, else null>",
  "authorOrEntity": "<authoring department, person, or entity if identifiable, else null>",
  "controlReference": "<control ID / reference number if present, else null>",
  "entityName": "<business unit or subsidiary name if identifiable, else null>",
  "summary": "<2–3 sentence factual summary of the document's main purpose>",
  "keyTopics": ["<topic1>", "<topic2>", "<topic3>"]
}}

Document excerpt (first 3000 characters):
{text}

Return ONLY the JSON object. No preamble, no markdown fences."""


def _call_ollama_sync(prompt: str, model: str, ollama_url: str, timeout: int = 120) -> str:
    """Synchronous Ollama call suitable for use inside a Celery task."""
    import httpx
    resp = httpx.post(
        ollama_url,
        json={
            'model': model,
            'prompt': prompt,
            'stream': False,
            'options': {'num_predict': 1024, 'temperature': 0.1},
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json().get('response', '').strip()


def _parse_classify_response(raw: str) -> dict:
    """Extract JSON from LLM output, handling markdown fences."""
    import json
    text = raw.strip()
    if text.startswith('```'):
        text = text.split('```')[1]
        if text.startswith('json'):
            text = text[4:]
        text = text.strip()
    # Find first { ... } block
    start = text.find('{')
    end = text.rfind('}')
    if start != -1 and end != -1:
        text = text[start:end + 1]
    return json.loads(text)


@celery.task(
    bind=True,
    name='document_tasks.classify_aderm_document',
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
    soft_time_limit=180,
    time_limit=200,
)
def classify_aderm_document(self: Task, document_id: str, audit_id: str) -> dict:
    """
    Use Qwen Analyst (14b) to classify a parsed ADERM document and extract
    structured metadata: type, date, author, control reference, entity name.

    Runs automatically after parse_aderm_document succeeds.
    Stores results in doc.doc_metadata['classification'].
    Emits 'document_classified' websocket event on completion.

    Failures are non-fatal — the document remains usable without classification.
    """
    logger.info('Classifying document %s for audit %s', document_id, audit_id)

    try:
        doc = db.session.get(Document, document_id)
        if not doc:
            return {'success': False, 'error': 'Document not found'}

        meta = doc.doc_metadata or {}
        parsed_text = meta.get('parsedText', '')
        if not parsed_text:
            return {'success': False, 'error': 'No parsedText available — run parse first'}

        # Build prompt with first 3000 chars of extracted text
        prompt = _CLASSIFY_PROMPT_TEMPLATE.format(text=parsed_text[:3000])

        # Use Analyst-tier model (14b) — right balance of accuracy vs. speed on air-gapped CPU
        analyst_model = os.getenv('AGENT_MODEL_ANALYST', 'qwen2.5:14b-instruct')
        base_url = os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        ollama_url = f"{base_url.rstrip('/')}/api/generate"

        try:
            raw_response = _call_ollama_sync(prompt, analyst_model, ollama_url)
            classification = _parse_classify_response(raw_response)
        except Exception as llm_exc:
            logger.warning('Classification LLM call failed for doc %s: %s', document_id, llm_exc)
            raise self.retry(exc=llm_exc)

        # Persist classification into doc_metadata
        doc.doc_metadata = {
            **meta,
            'classification': {
                **classification,
                'classifiedAt': datetime.utcnow().isoformat(),
                'modelUsed': analyst_model,
            },
        }

        # Promote AI-inferred document type if the stub was generic
        ai_type = classification.get('documentType')
        if ai_type and doc.document_type in ('evidence', 'other', None, ''):
            doc.document_type = ai_type

        db.session.commit()

        # Push live update to Evidence Vault panel
        try:
            from ..api.websocket import push_event
            push_event('document_classified', {
                'auditId': audit_id,
                'documentId': document_id,
                'classification': classification,
            })
        except Exception as ws_exc:
            logger.warning('websocket push failed after classify: %s', ws_exc)

        logger.info(
            'Classified document %s as %s (%s)',
            document_id, ai_type, classification.get('entityName', '?'),
        )
        return {'success': True, 'documentId': document_id, 'documentType': ai_type}

    except self.MaxRetriesExceededError:
        logger.error('classify_aderm_document max retries exceeded for doc %s', document_id)
        return {'success': False, 'error': 'Max retries exceeded'}

    except SoftTimeLimitExceeded:
        logger.error('classify_aderm_document timed out for doc %s', document_id)
        return {'success': False, 'error': 'Task timed out'}


# ---------------------------------------------------------------------------
# Studio agent processing task
# ---------------------------------------------------------------------------

_AGENT_SOFT_LIMIT = 540   # 9 min
_AGENT_HARD_LIMIT = 600   # 10 min
_HIGH_CONFIDENCE_THRESHOLD = 0.80


@celery.task(
    bind=True,
    name='document_tasks.process_document_with_agents',
    max_retries=2,
    default_retry_delay=30,
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=_AGENT_SOFT_LIMIT,
    time_limit=_AGENT_HARD_LIMIT,
)
def process_document_with_agents(self: Task, document_id: str, document_type: str,
                                  audit_id: str | None = None) -> dict:
    """
    Fan-out to all Studio YAML agents triggered by a document event.

    StudioOrchestrator is fully async; we bridge into it with asyncio.run().
    Results are already persisted by the orchestrator (_persist_result writes
    AgentAnalysisResult rows). This task only handles post-run notifications.

    High-confidence results (confidence_score > 0.80) trigger an email to the
    audit's assigned auditor so they can act without polling the UI.
    """
    logger.info(
        'process_document_with_agents: doc=%s type=%s audit=%s',
        document_id, document_type, audit_id,
    )

    try:
        from ..services.agent_orchestrator import studio_orchestrator

        summary = asyncio.run(
            studio_orchestrator.process_document(
                document_id=document_id,
                document_type=document_type,
                audit_id=audit_id,
            )
        )

        agents_run = summary.get('agents_run', 0)
        agents_succeeded = summary.get('agents_succeeded', 0)
        logger.info(
            'Studio agents complete for doc=%s: ran=%d succeeded=%d',
            document_id, agents_run, agents_succeeded,
        )

        # Notify auditor if any agent returned high-confidence output
        if agents_succeeded > 0:
            _notify_high_confidence(document_id, audit_id, summary.get('results', []))

        return {
            'success': True,
            'documentId': document_id,
            'agentsRun': agents_run,
            'agentsSucceeded': agents_succeeded,
        }

    except SoftTimeLimitExceeded:
        logger.error('process_document_with_agents timed out for doc %s', document_id)
        return {'success': False, 'error': 'Task timed out', 'documentId': document_id}

    except self.MaxRetriesExceededError:
        logger.error('process_document_with_agents max retries for doc %s', document_id)
        return {'success': False, 'error': 'Max retries exceeded', 'documentId': document_id}

    except Exception as exc:
        logger.exception('process_document_with_agents error for doc %s', document_id)
        raise self.retry(exc=exc)


def _notify_high_confidence(document_id: str, audit_id: str | None,
                             results: list) -> None:
    """Email the assigned auditor when any agent result exceeds the confidence threshold."""
    if not audit_id:
        return

    high_conf = [
        r for r in results
        if isinstance(r.get('confidence_score'), (int, float))
        and r['confidence_score'] > _HIGH_CONFIDENCE_THRESHOLD
    ]
    if not high_conf:
        return

    try:
        audit = db.session.get(Audit, audit_id)
        if not audit:
            return
        assignee = db.session.get(User, audit.assigned_to) if audit.assigned_to else None
        if not assignee:
            return

        from ..services.email_service import EmailService
        EmailService.send_agent_high_confidence_alert(
            user=assignee,
            audit=audit,
            document_id=document_id,
            high_confidence_results=high_conf,
        )
        logger.info(
            'Sent high-confidence agent alert to %s for doc %s (%d result(s))',
            assignee.email, document_id, len(high_conf),
        )
    except Exception as exc:
        # Non-fatal — don't fail the task over a notification error
        logger.warning('Failed to send high-confidence agent alert: %s', exc)


# ---------------------------------------------------------------------------
# Webhook retry beat task
# ---------------------------------------------------------------------------

MAX_WEBHOOK_RETRIES = 5  # after this, permanently reject

# Back-off ladder in minutes: 5, 15, 60, 240, 1440
_RETRY_LADDER = [5, 15, 60, 240, 1440]


def _replay_aderm_document_approved(wl: WebhookDeliveryLog):
    """
    Re-run the document-approved processing logic from a stored payload.
    Raises on failure so the caller can mark the log accordingly.
    """
    data = wl.payload

    audit_id = data.get('auditId')
    aderm_doc_id = data.get('documentId')
    doc_name = data.get('documentName', 'unnamed')
    doc_url = data.get('documentUrl')
    doc_type = data.get('documentType', 'evidence')
    mime_type = data.get('mimeType', 'application/octet-stream')
    file_size = int(data.get('fileSize', 0))

    if not audit_id or not aderm_doc_id or not doc_url:
        raise ValueError('Stored payload is missing required fields — cannot replay')

    # Idempotency: already processed on a previous attempt
    existing = Document.query.filter_by(external_id=aderm_doc_id, audit_id=audit_id).first()
    if existing:
        wl.mark_processed(document_id=existing.id)
        return

    audit = db.session.get(Audit, audit_id)
    if not audit:
        raise LookupError(f'Audit {audit_id} still not found during retry')

    doc = Document(
        filename=doc_name,
        original_filename=doc_name,
        file_path='',
        file_size=file_size,
        mime_type=mime_type,
        document_type=doc_type,
        audit_id=audit_id,
        uploaded_by=audit.assigned_to or audit.created_by,
        source='aderm',
        status='approved',
        external_id=aderm_doc_id,
        external_url=doc_url,
        description=f'Approved document received from ADERM (retry): {doc_name}',
    )
    db.session.add(doc)
    db.session.flush()

    wl.mark_processed(document_id=doc.id)

    if audit.auto_parse_documents:
        parse_aderm_document.delay(doc.id, audit_id)
    else:
        try:
            from ..services.email_service import EmailService
            assignee = db.session.get(User, audit.assigned_to) if audit.assigned_to else None
            if assignee:
                EmailService.send_aderm_document_ready(assignee, audit, doc)
        except Exception as email_exc:
            logger.warning('Retry: failed to send ADERM doc email: %s', email_exc)


@celery.task(
    name='document_tasks.retry_failed_webhooks',
    acks_late=True,
    reject_on_worker_lost=True,
)
def retry_failed_webhooks():
    """
    Celery beat task — runs every 5 minutes.
    Picks up WebhookDeliveryLog entries with status='failed' whose next_retry_at is due,
    replays the payload, and advances the retry counter / back-off schedule.
    Permanently rejects entries that exceed MAX_WEBHOOK_RETRIES.
    """
    from datetime import datetime as _dt, timedelta

    now = _dt.utcnow()

    due = (
        WebhookDeliveryLog.query
        .filter(
            WebhookDeliveryLog.status == 'failed',
            WebhookDeliveryLog.next_retry_at <= now,
        )
        .order_by(WebhookDeliveryLog.next_retry_at)
        .limit(50)      # process at most 50 per run to avoid long-running beat tasks
        .all()
    )

    if not due:
        return {'retried': 0, 'rejected': 0}

    retried = 0
    rejected = 0

    for wl in due:
        if wl.retry_count >= MAX_WEBHOOK_RETRIES:
            wl.mark_dead_letter(
                f'Exceeded maximum retry attempts ({MAX_WEBHOOK_RETRIES}). '
                f'Last error: {wl.error_message}'
            )
            rejected += 1
            try:
                db.session.commit()
            except Exception:
                db.session.rollback()
            continue

        # Mark as 'retried' so concurrent beat runs skip it
        wl.status = 'retried'
        wl.retry_count += 1
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
            continue

        try:
            if wl.source == 'aderm' and wl.event_type == 'document_approved':
                _replay_aderm_document_approved(wl)
            else:
                wl.mark_rejected(f'No replay handler for {wl.source}/{wl.event_type}')

            db.session.commit()
            retried += 1
            logger.info('webhook_retry: processed wl=%s (attempt %d)', wl.id, wl.retry_count)

        except Exception as exc:
            db.session.rollback()
            ladder_idx = min(wl.retry_count, len(_RETRY_LADDER) - 1)
            next_retry = now + timedelta(minutes=_RETRY_LADDER[ladder_idx])
            try:
                wl.mark_failed(error=str(exc), next_retry_at=next_retry)
                db.session.commit()
            except Exception:
                db.session.rollback()
            logger.warning(
                'webhook_retry: wl=%s attempt %d failed: %s — next retry at %s',
                wl.id, wl.retry_count, exc, next_retry,
            )

    logger.info('webhook_retry complete: retried=%d rejected=%d', retried, rejected)
    return {'retried': retried, 'rejected': rejected}
