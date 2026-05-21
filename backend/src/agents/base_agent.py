import json
import logging
import os
import time
from typing import Dict, Any, Optional, List
import httpx
from datetime import datetime
from dataclasses import dataclass, field
from ..constants import (
    MODEL_TIER_BRAIN_TAG,
    MODEL_TIER_ANALYST_TAG,
    TIMEOUT_MODEL_BRAIN,
    TIMEOUT_MODEL_ANALYST,
    TIMEOUT_MODEL_FAST,
)

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@dataclass
class AgentTask:
    """
    Represents a task to be processed by an agent.
    """
    task_type: str
    payload: Dict[str, Any]
    audit_id: Optional[str] = None
    created_by: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class BaseAuraAgent:
    """
    Base class for all AURA AI Agents.
    Provides common functionality: Ollama interaction, task processing, metrics, error handling.
    """

    def __init__(
        self,
        name: str,
        description: str,
        model_name: str = None,
        ollama_url: str = None
    ):
        self.name = name
        self.description = description
        # Default to the Fast tier; subclasses override with ANALYST or BRAIN.
        self.model_name = model_name or os.getenv('AGENT_MODEL_FAST', 'qwen2.5:7b-instruct')
        _base = os.getenv("OLLAMA_API_URL", "http://localhost:11434")
        _resolved = ollama_url or _base
        # Normalise to always end with /api/generate regardless of what the
        # caller passed (bare base URL or already-suffixed path).
        self.ollama_url = (
            _resolved if _resolved.rstrip('/').endswith('/api/generate')
            else f"{_resolved.rstrip('/')}/api/generate"
        )
        _env_timeout = int(os.getenv('OLLAMA_TIMEOUT', '0'))
        if _env_timeout:
            self._ollama_timeout = _env_timeout
        elif MODEL_TIER_BRAIN_TAG in self.model_name:
            self._ollama_timeout = TIMEOUT_MODEL_BRAIN
        elif MODEL_TIER_ANALYST_TAG in self.model_name:
            self._ollama_timeout = TIMEOUT_MODEL_ANALYST
        else:
            self._ollama_timeout = TIMEOUT_MODEL_FAST
        self.metrics = {
            "total_tasks": 0,
            "successful_tasks": 0,
            "failed_tasks": 0,
            "avg_response_time_ms": 0,
            "last_activity": None
        }

    @property
    def system_prompt(self) -> str:
        """Override in child classes. Defines agent's role."""
        raise NotImplementedError("Subclasses must define system_prompt")

    @property
    def supported_task_types(self) -> List[str]:
        """Override in child classes. List of tasks this agent can handle."""
        raise NotImplementedError("Subclasses must define supported_task_types")

    async def process_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main entry point. Must be overridden by child classes.
        Returns structured result or error.
        """
        raise NotImplementedError("Subclasses must implement process_task")

    async def _call_ollama(self, prompt: str, max_tokens: int = 2048) -> str:
        """
        Calls Ollama API with given prompt.
        Returns raw response text.
        """
        try:
            start_time = time.perf_counter()
            async with httpx.AsyncClient(timeout=self._ollama_timeout) as client:
                response = await client.post(
                    self.ollama_url,
                    json={
                        "model": self.model_name,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "num_predict": max_tokens,
                            "temperature": 0.3
                        }
                    }
                )
                response.raise_for_status()
                data = response.json()
                end_time = time.perf_counter()
                duration_ms = int((end_time - start_time) * 1000)

                # Update metrics
                self.metrics["total_tasks"] += 1
                self.metrics["last_activity"] = datetime.now().isoformat()
                self._update_avg_duration(duration_ms)

                return data.get("response", "").strip()

        except Exception as e:
            logger.error(f"[{self.name}] Ollama call failed: {e}")
            raise RuntimeError(f"LLM service unavailable: {str(e)}")

    async def _parse_json_output(self, raw_text: str) -> Dict[str, Any]:
        """
        Tries to extract JSON from LLM output.
        Handles: plain JSON, ```json...``` fences, ``` fences, and JSON
        embedded anywhere in surrounding prose.
        If all strategies fail, returns an error structure.
        """
        import re as _re

        clean_text = raw_text.strip()

        # Strategy 1: strip markdown fences (```json or ``` without label)
        fence_match = _re.match(r'^```(?:json)?\s*([\s\S]+?)\s*```', clean_text, _re.IGNORECASE)
        if fence_match:
            clean_text = fence_match.group(1).strip()

        # Strategy 2: direct parse
        try:
            parsed = json.loads(clean_text)
            return {"success": True, "data": parsed, "raw_output": raw_text}
        except json.JSONDecodeError:
            pass

        # Strategy 3: extract the first {...} or [...] block from surrounding prose
        for pattern in (r'\{[\s\S]*\}', r'\[[\s\S]*\]'):
            m = _re.search(pattern, raw_text)
            if m:
                try:
                    parsed = json.loads(m.group())
                    return {"success": True, "data": parsed, "raw_output": raw_text}
                except json.JSONDecodeError:
                    pass

        logger.warning("[%s] Failed to parse JSON from LLM output (len=%d)", self.name, len(raw_text))
        return {
            "success": False,
            "error": "LLM did not return valid JSON",
            "raw_output": raw_text,
        }

    def _update_avg_duration(self, duration_ms: int):
        """Update moving average of response time."""
        total = self.metrics["total_tasks"]
        current_avg = self.metrics["avg_response_time_ms"]
        new_avg = ((current_avg * (total - 1)) + duration_ms) / total
        self.metrics["avg_response_time_ms"] = int(new_avg)

    def get_health_check(self) -> Dict[str, Any]:
        """Returns health status for monitoring."""
        return {
            "name": self.name,
            "description": self.description,
            "model": self.model_name,
            "metrics": self.metrics,
            "is_ready": True
        }

    def validate_task(self, task: Dict[str, Any]) -> bool:
        """Validates if task type is supported."""
        task_type = task.get("task_type")
        if not task_type:
            return False
        return task_type in self.supported_task_types

    async def invoke(self, prompt: str, parse_json: bool = False, max_tokens: int = 2048) -> Dict[str, Any]:
        """
        Invoke the LLM with a prompt and optionally parse JSON output.
        This is a convenience method used by child classes.

        Args:
            prompt: The prompt to send to the LLM
            parse_json: Whether to parse the response as JSON
            max_tokens: Maximum tokens to generate

        Returns:
            Dict containing the response or parsed JSON
        """
        try:
            raw_response = await self._call_ollama(prompt, max_tokens)

            if parse_json:
                parsed = await self._parse_json_output(raw_response)
                return parsed
            else:
                return {
                    "success": True,
                    "response": raw_response,
                    "raw_response": raw_response
                }
        except Exception as e:
            logger.error(f"[{self.name}] Error in invoke: {e}")
            return {
                "success": False,
                "error": str(e),
                "raw_response": ""
            }