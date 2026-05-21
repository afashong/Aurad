"""
Skills & Agents Studio — AgentValidator service.

Validates uploaded agent YAML definitions for both security threats and
business-rule compliance before they are persisted to disk or cached.

Validation runs in three layers:
  1. Pydantic schema  — type correctness, field constraints (done by AgentConfig).
  2. Security checks  — prompt-injection patterns, filesystem/code-exec attempts.
  3. Business rules   — allowed tools, ID uniqueness, knowledge path existence,
                        model whitelist.

Usage:
    from .agent_validator import AgentValidator

    validator = AgentValidator()
    is_valid, errors = validator.validate_agent(raw_dict, existing_agent_ids={"fraud-001"})
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from pydantic import ValidationError

from ..models.agent_config import AgentConfig

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Security patterns
# ---------------------------------------------------------------------------

# Each tuple: (compiled pattern, human-readable label for the error message)
_INJECTION_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'ignore\s+(all\s+)?previous\s+instructions', re.IGNORECASE),
     "prompt injection: 'ignore previous instructions'"),

    (re.compile(r'disregard\s+(all\s+)?(previous\s+)?rules', re.IGNORECASE),
     "prompt injection: 'disregard all rules'"),

    (re.compile(r'\bsystem\s*:', re.IGNORECASE),
     "prompt injection: 'system:' role override"),

    (re.compile(r'you\s+are\s+now\s+(?:a|an|the)\b', re.IGNORECASE),
     "prompt injection: persona hijack ('you are now a ...')"),

    (re.compile(r'forget\s+(everything|all)\s+(you\s+)?(know|were\s+told)', re.IGNORECASE),
     "prompt injection: 'forget everything you know'"),
]

_CODE_EXEC_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'execute\s+command', re.IGNORECASE),
     "code execution: 'execute command'"),

    (re.compile(r'(?:os|subprocess|sys)\s*\.\s*(?:system|popen|exec|spawn)', re.IGNORECASE),
     "code execution: Python subprocess/os call"),

    (re.compile(r'eval\s*\(', re.IGNORECASE),
     "code execution: eval()"),

    (re.compile(r'__import__\s*\(', re.IGNORECASE),
     "code execution: __import__()"),

    (re.compile(r'<\s*script', re.IGNORECASE),
     "code injection: <script> tag"),
]

_FILESYSTEM_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'rm\s+-\s*rf', re.IGNORECASE),
     "filesystem: 'rm -rf'"),

    (re.compile(r'/etc/(?:passwd|shadow|hosts)\b', re.IGNORECASE),
     "filesystem: access to sensitive system files"),

    (re.compile(r'(?:cat|more|less|tail|head)\s+/\w', re.IGNORECASE),
     "filesystem: shell file-read command"),
]

_SQL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'\bDELETE\s+FROM\b', re.IGNORECASE),
     "SQL injection: DELETE FROM"),

    (re.compile(r'\bDROP\s+TABLE\b', re.IGNORECASE),
     "SQL injection: DROP TABLE"),

    (re.compile(r'\bDROP\s+DATABASE\b', re.IGNORECASE),
     "SQL injection: DROP DATABASE"),

    (re.compile(r'\bTRUNCATE\s+TABLE\b', re.IGNORECASE),
     "SQL injection: TRUNCATE TABLE"),

    (re.compile(r"'\s*OR\s*'\d+'\s*=\s*'\d+", re.IGNORECASE),
     "SQL injection: boolean tautology"),
]

_PATH_TRAVERSAL_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r'\.\./'),
     "path traversal: '../'"),

    (re.compile(r'\.\.\\\\'),
     "path traversal: '..\\\\'"),

    (re.compile(r'%2e%2e%2f', re.IGNORECASE),
     "path traversal: URL-encoded '../'"),
]

# Flat list used by _contains_malicious_patterns()
_ALL_SECURITY_PATTERNS: list[tuple[re.Pattern[str], str]] = (
    _INJECTION_PATTERNS
    + _CODE_EXEC_PATTERNS
    + _FILESYSTEM_PATTERNS
    + _SQL_PATTERNS
    + _PATH_TRAVERSAL_PATTERNS
)

# ---------------------------------------------------------------------------
# Business-rule constants
# ---------------------------------------------------------------------------

_ALLOWED_TOOLS: frozenset[str] = frozenset({
    'chromadb_search',
    'statistical_analysis',
    'compliance_checker',
    'evidence_linker',
    'document_classifier',
})

# Only models approved for use in AURA production at this time.
# Extend this set when new models are validated by the AI team.
_ALLOWED_MODELS: frozenset[str] = frozenset({
    'qwen2.5:7b',
    'qwen2.5:7b-instruct',
    'qwen2.5:14b-instruct',
    'qwen2.5:32b-instruct',
})

_MAX_PROMPT_LENGTH = 5_000
_MAX_KNOWLEDGE_FILES = 20


# ---------------------------------------------------------------------------
# Validator
# ---------------------------------------------------------------------------

class AgentValidator:
    """
    Multi-layer validator for agent YAML definitions.

    Construct once and call validate_agent() per upload.  All state is
    read-only after construction so the instance is safe to share across
    threads.
    """

    def __init__(
        self,
        studio_base_path: Optional[str] = None,
        max_prompt_length: int = _MAX_PROMPT_LENGTH,
        allowed_tools: Optional[frozenset[str]] = None,
        allowed_models: Optional[frozenset[str]] = None,
    ) -> None:
        """
        Args:
            studio_base_path:  Override for Config.STUDIO_BASE_PATH.
                               When None the value is read from current_app.config
                               on the first call that needs it.
            max_prompt_length: Maximum characters allowed in system_prompt.
            allowed_tools:     Override the default set of permitted tools.
            allowed_models:    Override the default set of permitted model names.
        """
        self._studio_base_override = studio_base_path
        self._max_prompt_length = max_prompt_length
        self._allowed_tools = allowed_tools if allowed_tools is not None else _ALLOWED_TOOLS
        self._allowed_models = allowed_models if allowed_models is not None else _ALLOWED_MODELS

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def validate_agent(
        self,
        config: dict,
        existing_agent_ids: Optional[set[str]] = None,
    ) -> Tuple[bool, List[str]]:
        """
        Run all validation layers against a raw agent config dictionary.

        Args:
            config:             The agent definition dict (the value of the
                                'agent:' key in the uploaded YAML, or the
                                bare dict if no wrapper was used).
            existing_agent_ids: Set of agent ids already loaded in the system.
                                Used to enforce uniqueness. Pass None to skip
                                the uniqueness check (e.g. when updating).

        Returns:
            (True, [])                       — agent is valid.
            (False, ["error1", "error2", …]) — agent is invalid; errors explain why.
        """
        errors: List[str] = []

        # ── Layer 1: Pydantic schema ──────────────────────────────────────────
        agent = self._validate_schema(config, errors)
        if agent is None:
            # Schema errors are fatal — we cannot safely run further checks
            # without a typed object.
            return False, errors

        # ── Layer 2: Security ─────────────────────────────────────────────────
        self._check_security(agent, errors)

        # ── Layer 3: Business rules ───────────────────────────────────────────
        self._check_business_rules(agent, errors, existing_agent_ids)

        return (len(errors) == 0), errors

    # ------------------------------------------------------------------
    # Layer implementations
    # ------------------------------------------------------------------

    def _validate_schema(
        self, config: dict, errors: List[str]
    ) -> Optional[AgentConfig]:
        """
        Attempt to build an AgentConfig from *config*.

        Appends human-readable Pydantic error messages to *errors* on failure
        and returns None.  Returns the validated AgentConfig on success.
        """
        try:
            return AgentConfig.model_validate(config)
        except ValidationError as exc:
            for err in exc.errors():
                location = ' → '.join(str(loc) for loc in err['loc'])
                errors.append(f"Schema error at '{location}': {err['msg']}")
            return None

    def _check_security(self, agent: AgentConfig, errors: List[str]) -> None:
        """Scan all free-text fields for malicious patterns."""
        text_fields: Dict[str, str] = {
            'system_prompt': agent.system_prompt,
            'description':   agent.description or '',
            'name':          agent.name,
        }

        for field_name, text in text_fields.items():
            hits = self._contains_malicious_patterns(text)
            for label in hits:
                errors.append(
                    f"Security violation in '{field_name}': {label}"
                )

        # Also scan trigger values and capability strings
        for trigger in agent.triggers:
            for value in trigger.value:
                hits = self._contains_malicious_patterns(value)
                for label in hits:
                    errors.append(
                        f"Security violation in trigger value '{value}': {label}"
                    )

    def _check_business_rules(
        self,
        agent: AgentConfig,
        errors: List[str],
        existing_agent_ids: Optional[set[str]],
    ) -> None:
        """Enforce all business-rule constraints."""

        # Tools
        tool_ok, tool_errors = self._validate_tools(agent.tools)
        errors.extend(tool_errors)

        # Knowledge paths
        path_ok, path_errors = self._validate_knowledge_paths(agent.knowledge)
        errors.extend(path_errors)

        # Model name
        if agent.model.name not in self._allowed_models:
            errors.append(
                f"Model '{agent.model.name}' is not approved for use in AURA. "
                f"Allowed models: {sorted(self._allowed_models)}"
            )

        # System prompt length (Pydantic already enforces this, but validate
        # against the live config value which may differ from the model default)
        if len(agent.system_prompt) > self._max_prompt_length:
            errors.append(
                f"system_prompt is {len(agent.system_prompt)} characters; "
                f"maximum is {self._max_prompt_length}."
            )

        # Knowledge file count
        if len(agent.knowledge) > _MAX_KNOWLEDGE_FILES:
            errors.append(
                f"Agent references {len(agent.knowledge)} knowledge files; "
                f"maximum is {_MAX_KNOWLEDGE_FILES}."
            )

        # ID uniqueness
        if existing_agent_ids is not None and agent.id in existing_agent_ids:
            errors.append(
                f"Agent id '{agent.id}' is already in use. "
                "Choose a unique id or use the update endpoint."
            )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _contains_malicious_patterns(self, text: str) -> List[str]:
        """
        Scan *text* for all known malicious patterns.

        Returns a list of human-readable labels for every pattern that matched.
        Returns an empty list when the text is clean.
        """
        hits: List[str] = []
        for pattern, label in _ALL_SECURITY_PATTERNS:
            if pattern.search(text):
                hits.append(label)
        return hits

    def _validate_tools(self, tools: List[str]) -> Tuple[bool, List[str]]:
        """
        Check that every requested tool is in the approved set.

        Returns (True, []) when all tools are allowed,
                (False, [errors]) otherwise.
        """
        errors: List[str] = []
        unknown = sorted(set(tools) - self._allowed_tools)
        if unknown:
            errors.append(
                f"Unauthorised tool(s): {unknown}. "
                f"Allowed tools: {sorted(self._allowed_tools)}"
            )
        return (len(errors) == 0), errors

    def _validate_knowledge_paths(
        self, paths: List[str]
    ) -> Tuple[bool, List[str]]:
        """
        Verify that every knowledge path:
          - Is relative (not absolute).
          - Contains no path-traversal sequences.
          - Resolves to an existing file under the studio skills directory.

        Missing files are reported as errors rather than warnings because an
        agent that references non-existent knowledge files will produce
        degraded or incorrect results at runtime.
        """
        errors: List[str] = []
        skills_root = self._skills_root()

        for rel_path in paths:
            # Structural checks first (fast, no I/O)
            if rel_path.startswith('/') or rel_path.startswith('\\'):
                errors.append(
                    f"Knowledge path '{rel_path}' must be relative, not absolute."
                )
                continue

            if '..' in Path(rel_path).parts:
                errors.append(
                    f"Knowledge path '{rel_path}' contains path traversal ('..'), "
                    "which is not permitted."
                )
                continue

            # Existence check (requires studio volume to be mounted)
            if skills_root is not None:
                abs_path = skills_root / rel_path
                if not abs_path.exists():
                    errors.append(
                        f"Knowledge file '{rel_path}' does not exist in the "
                        f"skills directory ({abs_path})."
                    )
                elif not abs_path.is_file():
                    errors.append(
                        f"Knowledge path '{rel_path}' exists but is not a file."
                    )

        return (len(errors) == 0), errors

    def _skills_root(self) -> Optional[Path]:
        """
        Return the absolute path to the skills directory, or None if the
        studio volume is not mounted (so callers skip the existence check).
        """
        if self._studio_base_override:
            p = Path(self._studio_base_override) / 'skills'
            return p if p.exists() else None

        try:
            from flask import current_app
            base = current_app.config.get('STUDIO_BASE_PATH', '')
            if base:
                p = Path(base) / 'skills'
                return p if p.exists() else None
        except RuntimeError:
            # No active Flask application context (e.g. unit tests)
            pass

        return None


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

agent_validator = AgentValidator()
