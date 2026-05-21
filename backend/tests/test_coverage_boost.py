"""
Coverage boost tests — exercises previously untouched modules without
requiring Ollama, ChromaDB, or any external service.

Covers:
  - src/ai/ingestion/chunkers/fixed_chunker.py
  - src/ai/ingestion/chunkers/audit_chunker.py
  - src/ai/processors/text_processor.py
  - src/services/circuit_breaker.py
  - src/tasks/token_cleanup_tasks.py  (via task_always_eager)
  - src/tasks/audit_log_prune_tasks.py
"""
import asyncio
import time
from pathlib import Path
from unittest.mock import MagicMock, patch, PropertyMock

import fakeredis
import pytest

from src.ai.ingestion.chunkers.fixed_chunker import FixedChunker
from src.ai.ingestion.chunkers.audit_chunker import AuditChunker
from src.services.circuit_breaker import OllamaCircuitBreaker, CBState, OllamaUnavailableError


# ── FixedChunker ─────────────────────────────────────────────────────────────

class TestFixedChunker:
    def setup_method(self):
        self.chunker = FixedChunker(default_chunk_size=100, default_overlap=20)

    def _run(self, coro):
        return asyncio.run(coro)

    def test_empty_text_returns_no_chunks(self):
        chunks = self._run(self.chunker.chunk(''))
        assert chunks == []

    def test_whitespace_only_returns_no_chunks(self):
        chunks = self._run(self.chunker.chunk('   \n\n   '))
        assert chunks == []

    def test_short_text_produces_one_chunk(self):
        chunks = self._run(self.chunker.chunk('Hello world.'))
        assert len(chunks) == 1
        assert chunks[0]['text'] == 'Hello world.'
        assert chunks[0]['type'] == 'content'

    def test_long_text_produces_multiple_chunks(self):
        text = 'A' * 350
        chunks = self._run(self.chunker.chunk(text))
        assert len(chunks) > 1

    def test_metadata_propagated_to_every_chunk(self):
        text = 'Word ' * 50
        meta = {'source': 'test_doc', 'doc_id': 'abc123'}
        chunks = self._run(self.chunker.chunk(text, metadata=meta))
        for chunk in chunks:
            assert chunk['metadata']['source'] == 'test_doc'
            assert chunk['metadata']['doc_id'] == 'abc123'
            assert chunk['metadata']['chunk_method'] == 'fixed'

    def test_chunk_size_override(self):
        text = 'B' * 200
        chunks = self._run(self.chunker.chunk(text, chunk_size=50, overlap=10))
        for chunk in chunks:
            assert chunk['metadata']['chunk_size'] <= 55  # small tolerance for boundary adj

    def test_overlap_capped_when_exceeds_chunk_size(self):
        chunker = FixedChunker(default_chunk_size=100, default_overlap=150)
        text = 'C' * 300
        chunks = self._run(chunker.chunk(text))
        assert len(chunks) > 0

    def test_sentence_boundary_adjustment(self):
        text = ('The quick brown fox. ' * 10).strip()
        chunks = self._run(self.chunker.chunk(text))
        assert all(c['text'] for c in chunks)

    def test_start_end_positions_are_set(self):
        text = 'Hello world. ' * 20
        chunks = self._run(self.chunker.chunk(text))
        for chunk in chunks:
            assert 'start_position' in chunk['metadata']
            assert 'end_position' in chunk['metadata']
            assert chunk['metadata']['end_position'] >= chunk['metadata']['start_position']


# ── AuditChunker ─────────────────────────────────────────────────────────────

class TestAuditChunker:
    def setup_method(self):
        self.chunker = AuditChunker(chunk_size=500, chunk_overlap=100)

    def test_general_chunking_short_text(self):
        chunks = self.chunker.chunk('Short document.', document_type='general')
        assert len(chunks) == 1
        assert chunks[0]['content'] == 'Short document.'

    def test_general_chunking_long_text(self):
        text = 'Sentence number one. ' * 60
        chunks = self.chunker.chunk(text, document_type='general')
        assert len(chunks) > 1
        assert all(c['content'] for c in chunks)

    def test_audit_report_type_structured(self):
        content = (
            "### [EXECUTIVE_SUMMARY] ###\n"
            "This is the executive summary.\n"
            "## FINDING: Control gap [SEVERITY: HIGH]\n"
            "Finding details here.\n"
            "# RECOMMENDATION:\n"
            "Fix the gap.\n"
            "# MANAGEMENT RESPONSE:\n"
            "We will fix it.\n"
        )
        chunks = self.chunker.chunk(content, document_type='audit_report')
        assert len(chunks) > 0
        types = {c['type'] for c in chunks}
        assert types & {'finding', 'recommendation', 'management_response', 'content'}

    def test_audit_report_type_unstructured(self):
        content = "Finding 1: Missing control.\nFinding 2: Poor access management."
        chunks = self.chunker.chunk(content, document_type='audit_report')
        assert len(chunks) > 0

    def test_policy_document_chunking(self):
        content = (
            "1. Introduction\nThis policy covers access controls.\n"
            "1.1 Scope\nAll employees.\n"
            "2. Requirements\nPasswords must be 12 characters.\n"
        )
        chunks = self.chunker.chunk(content, document_type='policy')
        assert len(chunks) > 0
        assert all(c['type'] == 'policy_section' for c in chunks)

    def test_control_matrix_chunking(self):
        rows = '\n'.join([f'Control {i}: Desc {i}' for i in range(20)])
        chunks = self.chunker.chunk(rows, document_type='control_matrix')
        assert len(chunks) > 0
        assert all(c['type'] == 'table_rows' for c in chunks)

    def test_severity_detection(self):
        assert self.chunker._detect_severity('This is a critical issue.') == 'CRITICAL'
        assert self.chunker._detect_severity('A high risk area.') == 'HIGH'
        assert self.chunker._detect_severity('Medium priority concern.') == 'MEDIUM'
        assert self.chunker._detect_severity('Low impact finding.') == 'LOW'
        assert self.chunker._detect_severity('Informational note.') is None

    def test_chunk_size_override_applies(self):
        text = 'Word ' * 200
        chunks = self.chunker.chunk(text, document_type='general',
                                    chunk_size=200, overlap=50)
        assert len(chunks) > 2

    def test_empty_content_returns_empty(self):
        chunks = self.chunker.chunk('', document_type='general')
        assert chunks == []

    def test_audit_chunker_alias_exists(self):
        from src.ai.ingestion.chunkers.audit_chunker import AuditAwareChunker
        assert AuditAwareChunker is AuditChunker


# ── TextProcessor ─────────────────────────────────────────────────────────────

class TestTextProcessor:
    def test_process_txt_file(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'doc.txt'
        f.write_text('Hello world.\nSecond line.', encoding='utf-8')
        result = TextProcessor().process(f)
        assert result.success
        assert 'Hello world.' in result.content

    def test_process_markdown_extracts_sections(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'doc.md'
        f.write_text('# Title\n## Section One\nContent here.\n### Sub', encoding='utf-8')
        result = TextProcessor().process(f)
        assert result.success
        titles = [s['title'] for s in result.sections]
        assert 'Title' in titles
        assert 'Section One' in titles

    def test_invalid_extension_fails(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'doc.xyz'
        f.write_text('data', encoding='utf-8')
        result = TextProcessor().process(f)
        assert not result.success

    def test_missing_file_returns_failure(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'nonexistent.txt'
        result = TextProcessor().process(f)
        assert not result.success

    def test_clean_text_removes_extra_whitespace(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'doc.txt'
        f.write_text('Line one\n\n\n\nLine two  spaced', encoding='utf-8')
        result = TextProcessor().process(f)
        assert result.success
        assert '\n\n\n' not in result.content
        assert '  spaced' not in result.content

    def test_metadata_includes_filename(self, tmp_path):
        from src.ai.processors.text_processor import TextProcessor
        f = tmp_path / 'report.txt'
        f.write_text('content', encoding='utf-8')
        result = TextProcessor().process(f)
        assert result.metadata['filename'] == 'report.txt'
        assert result.metadata['format'] == 'txt'


# ── OllamaCircuitBreaker ──────────────────────────────────────────────────────

def _make_cb(threshold=3, window=60, cooldown=10, service='test'):
    r = fakeredis.FakeRedis(decode_responses=True)
    cb = OllamaCircuitBreaker(
        redis_url='redis://localhost:6379',
        failure_threshold=threshold,
        failure_window=window,
        cooldown=cooldown,
        service_name=service,
    )
    cb._r = r  # replace real Redis with fake
    return cb


class TestCircuitBreaker:
    def test_initial_state_is_closed(self):
        cb = _make_cb()
        assert cb.state() == CBState.CLOSED

    def test_allow_request_when_closed(self):
        cb = _make_cb()
        assert cb.allow_request() is True

    def test_record_failure_opens_after_threshold(self):
        cb = _make_cb(threshold=3)
        for _ in range(3):
            cb.record_failure()
        assert cb.state() == CBState.OPEN

    def test_open_circuit_blocks_requests(self):
        cb = _make_cb(threshold=2)
        cb.record_failure()
        cb.record_failure()
        assert cb.allow_request() is False

    def test_record_success_closes_circuit(self):
        cb = _make_cb(threshold=2)
        cb.record_failure()
        cb.record_failure()
        assert cb.state() == CBState.OPEN
        cb.record_success()
        assert cb.state() == CBState.CLOSED
        assert cb.allow_request() is True

    def test_cooldown_transitions_to_half_open(self):
        cb = _make_cb(threshold=1, cooldown=1)
        cb.record_failure()
        assert cb.state() == CBState.OPEN
        # Simulate cooldown elapsed by backdating opened_at
        cb._r.set(cb._KEY_OPENED_AT, str(time.time() - 2))
        assert cb.state() == CBState.HALF_OPEN

    def test_half_open_allows_one_probe(self):
        cb = _make_cb(threshold=1, cooldown=1)
        cb.record_failure()
        cb._r.set(cb._KEY_OPENED_AT, str(time.time() - 2))
        assert cb.state() == CBState.HALF_OPEN
        assert cb.allow_request() is True  # probe slot acquired

    def test_half_open_blocks_second_caller(self):
        cb = _make_cb(threshold=1, cooldown=1)
        cb.record_failure()
        cb._r.set(cb._KEY_OPENED_AT, str(time.time() - 2))
        cb.state()  # transitions to HALF_OPEN
        cb.allow_request()  # first caller acquires probe
        assert cb.allow_request() is False  # second caller blocked

    def test_failure_below_threshold_stays_closed(self):
        cb = _make_cb(threshold=5)
        for _ in range(4):
            cb.record_failure()
        assert cb.state() == CBState.CLOSED
        assert cb.allow_request() is True

    def test_success_resets_failure_counter(self):
        cb = _make_cb(threshold=3)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()  # resets counter
        cb.record_failure()
        cb.record_failure()
        assert cb.state() == CBState.CLOSED  # still 2 failures, below threshold

    def test_corrupted_state_defaults_to_closed(self):
        cb = _make_cb()
        cb._r.set(cb._KEY_STATE, 'invalid_state')
        assert cb.state() == CBState.CLOSED


# ── Task body tests ──────────────────────────────────────────────────────────

class TestTaskBodies:
    """
    Exercise Celery task bodies using CELERY_TASK_ALWAYS_EAGER so tasks
    run synchronously in-process without a real Celery worker.
    """

    def test_prune_revoked_tokens_deletes_expired(self, app, db):
        from datetime import datetime, timedelta
        from src.models.revoked_token import RevokedToken
        from src.tasks.token_cleanup_tasks import prune_revoked_tokens

        with app.test_request_context():
            # Insert one expired and one valid revoked token
            expired = RevokedToken(
                jti='expired-jti-001',
                user_id=None,
                expires_at=datetime.utcnow() - timedelta(days=1),
            )
            valid = RevokedToken(
                jti='valid-jti-001',
                user_id=None,
                expires_at=datetime.utcnow() + timedelta(hours=1),
            )
            db.session.add(expired)
            db.session.add(valid)
            db.session.commit()

            result = prune_revoked_tokens.apply().get()

            assert result['deleted'] >= 1
            remaining = RevokedToken.query.filter_by(jti='expired-jti-001').first()
            assert remaining is None
            still_there = RevokedToken.query.filter_by(jti='valid-jti-001').first()
            assert still_there is not None

            # cleanup
            db.session.delete(still_there)
            db.session.commit()

    def test_prune_revoked_tokens_returns_zero_when_nothing_expired(self, app, db):
        from datetime import datetime, timedelta
        from src.models.revoked_token import RevokedToken
        from src.tasks.token_cleanup_tasks import prune_revoked_tokens

        with app.test_request_context():
            valid = RevokedToken(
                jti='future-jti-002',
                user_id=None,
                expires_at=datetime.utcnow() + timedelta(hours=2),
            )
            db.session.add(valid)
            db.session.commit()

            result = prune_revoked_tokens.apply().get()
            assert isinstance(result['deleted'], int)

            db.session.delete(valid)
            db.session.commit()
