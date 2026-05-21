"""
Pydantic models for Skills & Agents Studio agent configuration validation.

These are NOT SQLAlchemy ORM models — they validate agent YAML definitions
loaded from the studio volume at runtime. They never touch the database.

Usage:
    from src.models.agent_config import AgentConfig

    config = AgentConfig.model_validate(yaml_dict)
"""

from __future__ import annotations

import re
from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------------------
# Allowed values — kept here rather than importing Config directly so these
# models can be imported in isolation (e.g. CLI tools, tests) without
# bootstrapping the full Flask application.
# ---------------------------------------------------------------------------

_ALLOWED_STATUSES: frozenset[str] = frozenset({'active', 'disabled', 'testing'})

_ALLOWED_TOOLS: frozenset[str] = frozenset({
    'chromadb_search',
    'statistical_analysis',
    'compliance_checker',
    'evidence_linker',
    'document_classifier',
})

_ALLOWED_TRIGGER_TYPES: frozenset[str] = frozenset({
    'document_type',
    'audit_type',
    'keyword',
})

# Ollama model name pattern: <family>:<tag>  e.g. qwen2.5:7b-instruct
_OLLAMA_MODEL_RE = re.compile(r'^[a-zA-Z0-9._-]+:[a-zA-Z0-9._-]+$')

_MAX_PROMPT_LENGTH = 5000


# ---------------------------------------------------------------------------
# Sub-models
# ---------------------------------------------------------------------------

class TriggerConfig(BaseModel):
    """Defines when an agent should be automatically invoked."""

    type: str = Field(..., description="Trigger category.")
    value: list[str] = Field(..., min_length=1, description="One or more trigger values.")

    @field_validator('type')
    @classmethod
    def validate_type(cls, v: str) -> str:
        if v not in _ALLOWED_TRIGGER_TYPES:
            raise ValueError(
                f"Invalid trigger type '{v}'. "
                f"Allowed: {sorted(_ALLOWED_TRIGGER_TYPES)}"
            )
        return v

    @field_validator('value', mode='before')
    @classmethod
    def coerce_value_to_list(cls, v: object) -> list[str]:
        """Accept a bare string as a single-element list for convenience."""
        if isinstance(v, str):
            return [v]
        return v  # type: ignore[return-value]


class ModelConfig(BaseModel):
    """LLM model parameters for the agent."""

    name: str = Field(
        default='qwen2.5:7b-instruct',
        description="Ollama model identifier in <family>:<tag> format.",
    )
    temperature: float = Field(
        default=0.3,
        ge=0.0,
        le=2.0,
        description="Sampling temperature. Lower = more deterministic.",
    )
    max_tokens: int = Field(
        default=2000,
        gt=0,
        le=32768,
        description="Maximum tokens in the model response.",
    )
    top_p: float = Field(
        default=0.9,
        gt=0.0,
        le=1.0,
        description="Nucleus sampling probability mass.",
    )

    @field_validator('name')
    @classmethod
    def validate_model_name(cls, v: str) -> str:
        if not _OLLAMA_MODEL_RE.match(v):
            raise ValueError(
                f"Invalid model name '{v}'. "
                "Expected format: <family>:<tag>  e.g. 'qwen2.5:7b-instruct'"
            )
        return v


class OutputConfig(BaseModel):
    """Controls how the agent formats its response."""

    format: Literal['structured', 'markdown', 'plain'] = Field(
        default='structured',
        description="Response format.",
    )
    include_confidence: bool = Field(
        default=True,
        description="Whether to include a confidence score in the output.",
    )
    include_sources: bool = Field(
        default=True,
        description="Whether to cite source documents in the output.",
    )


class PerformanceConfig(BaseModel):
    """Runtime performance and caching settings."""

    max_concurrent_requests: int = Field(
        default=2,
        ge=1,
        le=10,
        description="Maximum simultaneous requests handled by this agent.",
    )
    timeout_seconds: int = Field(
        default=120,
        ge=10,
        le=600,
        description="Request timeout in seconds.",
    )
    cache_results: bool = Field(
        default=False,
        description="Whether to cache identical requests.",
    )
    cache_ttl_hours: int = Field(
        default=24,
        ge=1,
        le=168,  # 7 days
        description="Cache time-to-live in hours. Ignored when cache_results is False.",
    )

    @model_validator(mode='after')
    def cache_ttl_requires_cache_enabled(self) -> 'PerformanceConfig':
        if self.cache_ttl_hours != 24 and not self.cache_results:
            raise ValueError(
                "'cache_ttl_hours' has no effect when 'cache_results' is False."
            )
        return self


# ---------------------------------------------------------------------------
# Root model
# ---------------------------------------------------------------------------

class AgentConfig(BaseModel):
    """
    Full agent definition as loaded from a YAML file in the studio volume.

    YAML files must contain a top-level 'agent:' key. Strip that wrapper
    before passing to this model:

        raw = yaml.safe_load(file)
        config = AgentConfig.model_validate(raw['agent'])
    """

    # Identity
    id: str = Field(
        ...,
        min_length=3,
        max_length=64,
        pattern=r'^[a-zA-Z0-9_-]+$',
        description="Unique agent identifier. Alphanumeric, hyphens, and underscores only.",
    )
    name: str = Field(..., min_length=3, max_length=128, description="Human-readable agent name.")
    version: str = Field(
        default='1.0.0',
        pattern=r'^\d+\.\d+\.\d+$',
        description="Semantic version string.",
    )
    author: Optional[str] = Field(default=None, max_length=128)
    created: Optional[date] = Field(default=None, description="Creation date (YYYY-MM-DD).")
    description: Optional[str] = Field(default=None, max_length=1000)

    # Lifecycle
    status: str = Field(
        default='active',
        description=f"Agent lifecycle status. Allowed: {sorted(_ALLOWED_STATUSES)}",
    )

    # Behaviour
    triggers: list[TriggerConfig] = Field(
        default_factory=list,
        description="Conditions that cause this agent to be auto-selected.",
    )
    capabilities: list[str] = Field(
        default_factory=list,
        description="Skill tags this agent can exercise (e.g. 'anomaly_detection').",
    )
    system_prompt: str = Field(
        ...,
        min_length=10,
        description="System prompt injected at the start of every session.",
    )
    tools: list[str] = Field(
        default_factory=list,
        description=f"Tools the agent may call. Allowed: {sorted(_ALLOWED_TOOLS)}",
    )
    knowledge: list[str] = Field(
        default_factory=list,
        description="Relative paths (within the studio volume) to knowledge files.",
    )

    # Sub-configs
    model: ModelConfig = Field(default_factory=ModelConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    performance: PerformanceConfig = Field(default_factory=PerformanceConfig)

    # ------------------------------------------------------------------ #
    # Validators                                                           #
    # ------------------------------------------------------------------ #

    @field_validator('status')
    @classmethod
    def validate_status(cls, v: str) -> str:
        if v not in _ALLOWED_STATUSES:
            raise ValueError(
                f"Invalid status '{v}'. Allowed: {sorted(_ALLOWED_STATUSES)}"
            )
        return v

    @field_validator('tools')
    @classmethod
    def validate_tools(cls, v: list[str]) -> list[str]:
        unknown = set(v) - _ALLOWED_TOOLS
        if unknown:
            raise ValueError(
                f"Unknown tool(s): {sorted(unknown)}. "
                f"Allowed: {sorted(_ALLOWED_TOOLS)}"
            )
        return v

    @field_validator('system_prompt')
    @classmethod
    def validate_system_prompt_length(cls, v: str) -> str:
        if len(v) > _MAX_PROMPT_LENGTH:
            raise ValueError(
                f"system_prompt is {len(v)} characters; "
                f"maximum allowed is {_MAX_PROMPT_LENGTH}."
            )
        return v.strip()

    @field_validator('knowledge')
    @classmethod
    def validate_knowledge_paths(cls, v: list[str]) -> list[str]:
        """Knowledge paths must not be absolute or contain path traversal."""
        for path in v:
            if path.startswith('/') or '..' in path:
                raise ValueError(
                    f"Knowledge path '{path}' must be relative and must not "
                    "contain '..'. Paths are resolved against the studio volume."
                )
        return v

    @field_validator('id')
    @classmethod
    def validate_id_not_reserved(cls, v: str) -> str:
        reserved = {'system', 'core', 'default', 'aura'}
        if v.lower() in reserved:
            raise ValueError(
                f"Agent id '{v}' is reserved. Choose a different identifier."
            )
        return v
