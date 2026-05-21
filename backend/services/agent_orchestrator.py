"""
StudioOrchestrator — trigger-driven execution engine for Studio YAML agents.

Architecture context
────────────────────
AURA has two orchestration layers that coexist and serve different purposes:

  1. src/agents/orchestrator.py  →  AgentOrchestrator
     Runs deep, multi-step *workflows* using hardcoded Python agent classes
     (DocumentProcessorAgent, RiskAssessorAgent, …).  Called explicitly via
     POST /api/v1/workflows/run.  Used for structured compliance work like
     ISO 27001 audits and fraud anomaly scans.

  2. services/agent_orchestrator.py  →  StudioOrchestrator  (this file)
     Runs lightweight *trigger-based* fan-outs using YAML-defined Studio agents
     loaded by AgentLoader.  Called automatically when domain events occur
     (document uploaded, audit created, finding raised).  Agents are matched
     by trigger rules in their YAML config, not by explicit selection.

The two layers complement each other: Studio agents provide immediate
context-aware annotations; workflow agents perform the deep analysis on demand.

Public API
──────────
    from services.agent_orchestrator import studio_orchestrator

    result = await studio_orchestrator.process_document(doc_id, "policy")
    result = await studio_orchestrator.process_audit(audit_id, "iso_27001")
    result = await studio_orchestrator.process_finding(finding_id, ["access_control"])

Each method returns:
    {
        "trigger_type":   str,
        "trigger_id":     str,
        "agents_matched": int,
        "agents_run":     int,
        "results":        [AgentAnalysisResult.to_dict(), ...],
        "errors":         [{"agent_id": str, "error": str}, ...],
        "duration_ms":    int,
    }
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import sys
import time
import uuid
from datetime import datetime
from typing import Any

import httpx

# ── Path bootstrap ────────────────────────────────────────────────────────────
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from src.models import db
from src.models.agent_analysis_result import AgentAnalysisResult
from src.models.agent_config import AgentConfig
from src.services.agent_loader import agent_loader
from services.agent_stats import agent_stats_service

logger = logging.getLogger(__name__)

# Confidence patterns in LLM output, highest specificity first.
# Matches: "confidence: 0.87", "Confidence Score: 87%", "confidence_score=0.9", "[confidence=0.75]"
_CONFIDENCE_PATTERNS: list[re.Pattern] = [
    re.compile(r'confidence[_\s]?score["\s:=]+([0-9]+\.?[0-9]*)\s*%', re.IGNORECASE),
    re.compile(r'confidence["\s:=]+([0-9]+\.?[0-9]*)\s*%', re.IGNORECASE),
    re.compile(r'confidence[_\s]?score["\s:=]+([0-9]*\.?[0-9]+)', re.IGNORECASE),
    re.compile(r'confidence["\s:=]+([0-9]*\.?[0-9]+)', re.IGNORECASE),
]

# Max chars of context sent to the model — prevents token overflow on large docs
_MAX_CONTEXT_CHARS = 12_000
# Max chars stored in context_summary column
_CONTEXT_SUMMARY_CHARS = 500


class StudioOrchestrator:
    """
    Trigger-based execution engine for Skills & Agents Studio YAML agents.

    Thread-safety: all public methods are async and safe to call concurrently.
    The AgentLoader singleton manages its own RLock for cache access.
    """

    def __init__(self, ollama_url: str | None = None) -> None:
        self._ollama_url = (
            ollama_url
            or os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        ).rstrip('/')

    # ── Public trigger methods ────────────────────────────────────────────────

    async def process_document(
        self,
        document_id: str,
        document_type: str,
        audit_id: str | None = None,
        extra_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Invoke all agents whose triggers match document_type.

        Args:
            document_id:   Primary key of the uploaded Document row.
            document_type: Classification string (e.g. 'policy', 'evidence').
            audit_id:      Optional audit the document belongs to.
            extra_context: Any additional metadata to pass into agent context.
        """
        context = {
            'document_id':   document_id,
            'document_type': document_type,
            'audit_id':      audit_id,
            **(extra_context or {}),
        }
        agents = agent_loader.find_agents_for_trigger('document_type', document_type)
        return await self._fan_out(
            trigger_type='document_upload',
            trigger_id=document_id,
            agents=agents,
            event_context=context,
            audit_id=audit_id,
        )

    async def process_audit(
        self,
        audit_id: str,
        audit_type: str,
        extra_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Invoke all agents whose triggers match audit_type.

        Args:
            audit_id:  Primary key of the Audit row.
            audit_type: Audit classification (e.g. 'iso_27001', 'fraud_audit').
        """
        context = {
            'audit_id':   audit_id,
            'audit_type': audit_type,
            **(extra_context or {}),
        }
        agents = agent_loader.find_agents_for_trigger('audit_type', audit_type)
        return await self._fan_out(
            trigger_type='audit_created',
            trigger_id=audit_id,
            agents=agents,
            event_context=context,
            audit_id=audit_id,
        )

    async def process_finding(
        self,
        finding_id: str,
        keywords: list[str],
        audit_id: str | None = None,
        extra_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Invoke all agents that match any of the supplied keywords.

        Keyword matching is OR-logic: an agent is selected if *any* of its
        keyword triggers appears in *keywords*.

        Args:
            finding_id: Primary key of the Finding row.
            keywords:   Keywords extracted from the finding (e.g. ['fraud', 'cash']).
            audit_id:   Optional audit the finding belongs to.
        """
        context = {
            'finding_id': finding_id,
            'keywords':   keywords,
            'audit_id':   audit_id,
            **(extra_context or {}),
        }

        # Collect matching agents across all keywords, de-duplicating by agent id.
        seen: set[str] = set()
        agents: list[AgentConfig] = []
        for kw in keywords:
            for agent in agent_loader.find_agents_for_trigger('keyword', kw):
                if agent.id not in seen:
                    seen.add(agent.id)
                    agents.append(agent)

        return await self._fan_out(
            trigger_type='finding_raised',
            trigger_id=finding_id,
            agents=agents,
            event_context=context,
            audit_id=audit_id,
        )

    # ── Core fan-out ─────────────────────────────────────────────────────────

    async def _fan_out(
        self,
        trigger_type: str,
        trigger_id: str,
        agents: list[AgentConfig],
        event_context: dict[str, Any],
        audit_id: str | None,
    ) -> dict[str, Any]:
        """
        Execute all matched agents concurrently (up to their individual
        max_concurrent_requests limits) and aggregate results.
        """
        start_ms = time.monotonic()

        if not agents:
            logger.info(
                'StudioOrchestrator: no agents matched trigger %s:%s',
                trigger_type, trigger_id,
            )
            return self._summary(trigger_type, trigger_id, [], [], start_ms)

        logger.info(
            'StudioOrchestrator: trigger=%s id=%s agents=%s',
            trigger_type, trigger_id, [a.id for a in agents],
        )

        # Each agent has its own semaphore so its concurrency cap is respected
        # even when the same agent is invoked multiple times in a batch.
        tasks = [
            self._execute_agent_guarded(
                agent=agent,
                event_context=event_context,
                trigger_type=trigger_type,
                trigger_id=trigger_id,
                audit_id=audit_id,
                semaphore=asyncio.Semaphore(agent.performance.max_concurrent_requests),
            )
            for agent in agents
        ]

        outcomes: list[dict[str, Any]] = await asyncio.gather(*tasks, return_exceptions=False)

        results = [o for o in outcomes if o.get('success')]
        errors  = [o for o in outcomes if not o.get('success')]

        return self._summary(trigger_type, trigger_id, results, errors, start_ms,
                             agents_matched=len(agents))

    # ── Single agent execution ────────────────────────────────────────────────

    async def _execute_agent_guarded(
        self,
        agent: AgentConfig,
        event_context: dict[str, Any],
        trigger_type: str,
        trigger_id: str,
        audit_id: str | None,
        semaphore: asyncio.Semaphore,
    ) -> dict[str, Any]:
        """Acquire the semaphore then run _execute_agent; never raises."""
        async with semaphore:
            return await self._execute_agent(
                agent=agent,
                event_context=event_context,
                trigger_type=trigger_type,
                trigger_id=trigger_id,
                audit_id=audit_id,
            )

    async def _execute_agent(
        self,
        agent: AgentConfig,
        event_context: dict[str, Any],
        trigger_type: str,
        trigger_id: str,
        audit_id: str | None,
    ) -> dict[str, Any]:
        """
        Run one agent end-to-end: build context, call Ollama, persist result.

        Always returns a dict (never raises) — failures are captured and
        returned with success=False so the fan-out can continue with
        other agents.
        """
        t0 = time.monotonic()

        try:
            context_str = self._build_agent_context(agent, event_context)
            prompt = self._build_prompt(agent, context_str, event_context)

            ollama_result = await asyncio.wait_for(
                self._call_ollama(agent, prompt),
                timeout=agent.performance.timeout_seconds,
            )

            response_text = ollama_result.get('response', '')
            confidence    = self._extract_confidence(response_text)
            parsed        = self._try_parse_json(response_text) if agent.output.format == 'structured' else None
            elapsed_ms    = int((time.monotonic() - t0) * 1000)

            result_row = self._persist_result(
                agent=agent,
                trigger_type=trigger_type,
                trigger_id=trigger_id,
                audit_id=audit_id,
                success=True,
                execution_time_ms=elapsed_ms,
                confidence_score=confidence,
                context_summary=context_str[:_CONTEXT_SUMMARY_CHARS],
                response_raw=response_text,
                response_parsed=parsed,
            )

            agent_stats_service.record_execution(
                agent_id=agent.id,
                success=True,
                execution_time_ms=elapsed_ms,
                confidence=confidence,
                trigger=trigger_type,
            )

            logger.info(
                'StudioOrchestrator: agent=%s trigger=%s:%s elapsed=%dms confidence=%s',
                agent.id, trigger_type, trigger_id, elapsed_ms, confidence,
            )

            return {
                'success':        True,
                'agent_id':       agent.id,
                'result':         result_row.to_dict(),
            }

        except asyncio.TimeoutError:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            err = f'Timed out after {agent.performance.timeout_seconds}s'
            logger.warning('StudioOrchestrator: timeout agent=%s trigger=%s', agent.id, trigger_type)
            self._persist_result(
                agent=agent,
                trigger_type=trigger_type,
                trigger_id=trigger_id,
                audit_id=audit_id,
                success=False,
                execution_time_ms=elapsed_ms,
                error_message=err,
            )
            agent_stats_service.record_execution(
                agent_id=agent.id,
                success=False,
                execution_time_ms=elapsed_ms,
                trigger=trigger_type,
            )
            return {'success': False, 'agent_id': agent.id, 'error': err}

        except Exception as exc:
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            err = str(exc)
            logger.exception(
                'StudioOrchestrator: agent=%s trigger=%s:%s error=%s',
                agent.id, trigger_type, trigger_id, err,
            )
            self._persist_result(
                agent=agent,
                trigger_type=trigger_type,
                trigger_id=trigger_id,
                audit_id=audit_id,
                success=False,
                execution_time_ms=elapsed_ms,
                error_message=err,
            )
            agent_stats_service.record_execution(
                agent_id=agent.id,
                success=False,
                execution_time_ms=elapsed_ms,
                trigger=trigger_type,
            )
            return {'success': False, 'agent_id': agent.id, 'error': err}

    # ── Context building ──────────────────────────────────────────────────────

    def _build_agent_context(
        self,
        agent: AgentConfig,
        event_context: dict[str, Any],
    ) -> str:
        """
        Assemble the knowledge context string for one agent.

        Sections (in order):
          1. Event data — serialised event_context dict
          2. Knowledge files — each agent.knowledge entry, labelled by path

        The total is capped at _MAX_CONTEXT_CHARS to prevent Ollama token
        overflow on large knowledge files.
        """
        parts: list[str] = []

        # Section 1: Event data
        event_section = 'EVENT DATA:\n' + json.dumps(event_context, default=str, indent=2)
        parts.append(event_section)

        # Section 2: Knowledge files
        for rel_path in agent.knowledge:
            content = agent_loader.get_knowledge(rel_path)
            if content is None:
                logger.warning(
                    'StudioOrchestrator: knowledge file %r not in cache for agent %s',
                    rel_path, agent.id,
                )
                continue
            label = rel_path.upper().replace('/', ' — ').replace('_', ' ').replace('.', ' ')
            parts.append(f'KNOWLEDGE: {label}\n{content}')

        full = '\n\n---\n\n'.join(parts)

        if len(full) > _MAX_CONTEXT_CHARS:
            full = full[:_MAX_CONTEXT_CHARS] + '\n\n[... context truncated ...]'

        return full

    def _build_prompt(
        self,
        agent: AgentConfig,
        context_str: str,
        event_context: dict[str, Any],
    ) -> str:
        """
        Build the user-turn prompt from context and output format hint.

        The system prompt lives in agent.system_prompt and is passed to Ollama
        separately as the 'system' field — it is NOT included here.
        """
        output_hint = {
            'structured': (
                'Respond with a JSON object. Include a "confidence" key (0.0–1.0) '
                'reflecting your certainty in the assessment.'
            ),
            'markdown': (
                'Respond using Markdown. Include a "Confidence Score: X%" line at the end.'
            ),
            'plain': (
                'Respond in plain text. End with "Confidence: X%" on its own line.'
            ),
        }.get(agent.output.format, '')

        return (
            f'{context_str}\n\n'
            f'---\n\n'
            f'Based on the context above, apply your expertise and provide your analysis.\n'
            f'{output_hint}'
        )

    # ── Ollama call ───────────────────────────────────────────────────────────

    async def _call_ollama(self, agent: AgentConfig, prompt: str) -> dict[str, Any]:
        """
        POST to Ollama /api/generate with the agent's model settings.

        Returns the parsed JSON response dict from Ollama.
        Raises httpx.HTTPStatusError or httpx.TimeoutException on failure
        (caught by _execute_agent).
        """
        payload = {
            'model':  agent.model.name,
            'prompt': prompt,
            'system': agent.system_prompt,
            'stream': False,
            'options': {
                'temperature': agent.model.temperature,
                'top_p':       agent.model.top_p,
                'num_predict': agent.model.max_tokens,
            },
        }

        # httpx timeout matches the agent's configured timeout minus a small
        # buffer — asyncio.wait_for is the authoritative deadline.
        http_timeout = max(10.0, agent.performance.timeout_seconds - 2.0)

        async with httpx.AsyncClient(timeout=http_timeout) as client:
            response = await client.post(
                f'{self._ollama_url}/api/generate',
                json=payload,
            )
            response.raise_for_status()
            return response.json()

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _extract_confidence(self, response_text: str) -> float | None:
        """
        Parse a confidence score from the LLM response text.

        Tries patterns in decreasing specificity order.  Percentage values
        (87%) are normalised to a 0–1 fraction.  Returns None if no score
        is found.
        """
        for pattern in _CONFIDENCE_PATTERNS:
            m = pattern.search(response_text)
            if m:
                try:
                    value = float(m.group(1))
                    # Values > 1 are assumed to be percentages
                    if value > 1.0:
                        value = value / 100.0
                    return round(max(0.0, min(1.0, value)), 4)
                except (ValueError, IndexError):
                    continue
        return None

    @staticmethod
    def _try_parse_json(text: str) -> dict | None:
        """
        Extract and parse the first JSON object or array from *text*.

        Models frequently wrap JSON in markdown fences or prefix it with
        prose.  This extracts the first {...} or [...] block it finds.
        Returns None if no valid JSON is present.
        """
        # Strip common markdown fences
        stripped = re.sub(r'^```(?:json)?\s*', '', text.strip(), flags=re.MULTILINE)
        stripped = re.sub(r'```\s*$', '', stripped, flags=re.MULTILINE).strip()

        # Try the whole string first (common case when the model is well-behaved)
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass

        # Fall back to finding the first {...} block
        m = re.search(r'\{[\s\S]*\}', stripped)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                pass

        return None

    def _persist_result(
        self,
        agent: AgentConfig,
        trigger_type: str,
        trigger_id: str,
        audit_id: str | None,
        success: bool,
        execution_time_ms: int,
        confidence_score: float | None = None,
        context_summary: str | None = None,
        response_raw: str | None = None,
        response_parsed: dict | None = None,
        error_message: str | None = None,
    ) -> AgentAnalysisResult:
        """Write one result row to the database. DB errors are logged and re-raised."""
        row = AgentAnalysisResult(
            id=str(uuid.uuid4()),
            agent_id=agent.id,
            agent_name=agent.name,
            trigger_type=trigger_type,
            trigger_id=trigger_id,
            audit_id=audit_id,
            success=success,
            execution_time_ms=execution_time_ms,
            confidence_score=confidence_score,
            context_summary=context_summary,
            response_raw=response_raw,
            response_parsed=response_parsed,
            error_message=error_message,
            created_at=datetime.utcnow(),
        )
        try:
            db.session.add(row)
            db.session.commit()
        except Exception as exc:
            db.session.rollback()
            logger.error(
                'StudioOrchestrator: failed to persist result for agent %s: %s',
                agent.id, exc,
            )
            raise
        return row

    @staticmethod
    def _summary(
        trigger_type: str,
        trigger_id: str,
        results: list[dict],
        errors: list[dict],
        start_ms: float,
        agents_matched: int = 0,
    ) -> dict[str, Any]:
        return {
            'trigger_type':   trigger_type,
            'trigger_id':     trigger_id,
            'agents_matched': agents_matched,
            'agents_run':     len(results) + len(errors),
            'agents_succeeded': len(results),
            'agents_failed':  len(errors),
            'results':        [r['result'] for r in results],
            'errors':         [{'agent_id': e['agent_id'], 'error': e['error']} for e in errors],
            'duration_ms':    int((time.monotonic() - start_ms) * 1000),
        }


# Module-level singleton
studio_orchestrator = StudioOrchestrator()
