"""
Integration smoke test for the ISO 27001 agent workflow.

Requires a running Ollama instance and all three model tiers pulled.
NOT part of the regular pytest suite — run manually:

    python -m pytest backend/tests/test_agent_end_to_end.py -v -s \
        --no-header -rN

Or as a standalone script:

    python backend/tests/test_agent_end_to_end.py
"""
import asyncio
import json
import sys
import os
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv('RUN_OLLAMA_E2E') != 'true',
    reason="Ollama E2E is opt-in; set RUN_OLLAMA_E2E=true to run"
)

# Allow running as a standalone script from the repo root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.agents.orchestrator import AgentOrchestrator


async def _run_iso27001_flow():
    orchestrator = AgentOrchestrator()
    payload = {
        "organization_context": {"department": "IT Security"},
        "document_set": [{"title": "Access Control Policy"}]
    }
    result = await orchestrator.execute_workflow(
        workflow_type="WF-AUDIT-ISO27001-001",
        initial_payload=payload,
        audit_id="AUDIT-2026-001"
    )
    return result


def test_iso27001_workflow_completes():
    """Smoke test: ISO 27001 workflow returns a result dict without raising."""
    result = asyncio.run(_run_iso27001_flow())
    print(json.dumps(result, indent=2))
    assert isinstance(result, dict), "Workflow result must be a dict"
    assert 'error' not in result or result.get('success'), (
        f"Workflow reported failure: {result.get('error')}"
    )


if __name__ == "__main__":
    result = asyncio.run(_run_iso27001_flow())
    print(json.dumps(result, indent=2))
