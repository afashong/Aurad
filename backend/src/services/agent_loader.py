"""
Skills & Agents Studio — AgentLoader service.

Responsible for discovering, validating, caching, and managing agent
definitions stored as YAML files in the studio volume.

Agents are loaded from two directories:
  - CORE_AGENTS_PATH   : built-in agents shipped with AURA (read-only)
  - CUSTOM_AGENTS_PATH : user-uploaded agents (read/write)

Custom agents with the same `id` as a core agent take precedence, allowing
users to override built-in behaviour without modifying core files.

Knowledge files (frameworks, procedures, templates) referenced by agents
are read once and cached in memory to avoid repeated disk I/O.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml
from pydantic import ValidationError

from ..models.agent_config import AgentConfig
from .agent_validator import agent_validator

logger = logging.getLogger(__name__)


class AgentLoader:
    """
    Loads, validates, and caches agent definitions from the studio volume.

    Thread-safety: a reentrant lock guards all mutations of the internal
    caches so reload_agents() can be called safely from a background thread
    (e.g. a filesystem watcher) while request handlers read from the cache.
    """

    def __init__(
        self,
        core_agents_path: Optional[str] = None,
        custom_agents_path: Optional[str] = None,
        studio_base_path: Optional[str] = None,
    ) -> None:
        """
        Args:
            core_agents_path:   Override for Config.CORE_AGENTS_PATH.
            custom_agents_path: Override for Config.CUSTOM_AGENTS_PATH.
            studio_base_path:   Override for Config.STUDIO_BASE_PATH (used to
                                resolve relative knowledge paths).
        When any argument is None the value is read lazily from
        current_app.config on the first call that needs it, so the loader
        can be constructed outside a Flask application context.
        """
        self._core_path_override = core_agents_path
        self._custom_path_override = custom_agents_path
        self._studio_base_override = studio_base_path

        # agent_id -> AgentConfig (only active agents)
        self._agents: Dict[str, AgentConfig] = {}

        # relative knowledge path -> file content string
        self._knowledge_cache: Dict[str, str] = {}

        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Path resolution
    # ------------------------------------------------------------------

    def _get_config(self, key: str) -> str:
        """Read a config value from current_app when no override was given."""
        from flask import current_app  # local import — avoids circular deps
        return current_app.config[key]

    @property
    def _core_path(self) -> Path:
        return Path(self._core_path_override or self._get_config('CORE_AGENTS_PATH'))

    @property
    def _custom_path(self) -> Path:
        return Path(self._custom_path_override or self._get_config('CUSTOM_AGENTS_PATH'))

    @property
    def _disabled_path(self) -> Path:
        p = self._custom_path.parent / 'disabled'
        return p

    @property
    def _studio_base(self) -> Path:
        return Path(self._studio_base_override or self._get_config('STUDIO_BASE_PATH'))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_all_agents(self) -> None:
        """
        Discover and load all active agents from core and custom directories.

        Core agents are loaded first; custom agents with the same id overwrite
        them, enabling user-level overrides of built-in behaviour. Inactive
        agents (status != 'active') are silently skipped.
        """
        with self._lock:
            self._agents.clear()
            self._knowledge_cache.clear()

            core_agents = self._load_from_directory(self._core_path)
            custom_agents = self._load_from_directory(self._custom_path)

            # Merge — custom takes precedence over core
            merged = {**core_agents, **custom_agents}
            self._agents = merged
            self._preload_studio_skill_files()

            logger.info(
                "AgentLoader: loaded %d active agent(s) "
                "(%d core, %d custom, %d overrides).",
                len(merged),
                len(core_agents),
                len(custom_agents),
                len(set(core_agents) & set(custom_agents)),
            )

    def get_agent(self, agent_id: str) -> Optional[AgentConfig]:
        """Return a cached agent by id, or None if not found / not active."""
        return self._agents.get(agent_id)

    def find_agents_for_trigger(
        self, trigger_type: str, trigger_value: str
    ) -> List[AgentConfig]:
        """
        Return all active agents whose triggers match the given type + value.

        Args:
            trigger_type:  One of 'document_type', 'audit_type', 'keyword'.
            trigger_value: The concrete value to match against (case-insensitive).
        """
        matches: List[AgentConfig] = []
        needle = trigger_value.lower()

        for agent in self._agents.values():
            for trigger in agent.triggers:
                if trigger.type == trigger_type and any(
                    needle == v.lower() for v in trigger.value
                ):
                    matches.append(agent)
                    break  # one matching trigger is enough per agent

        return matches

    def upload_agent(self, yaml_content: str, filename: str) -> Dict[str, Any]:
        """
        Validate and write a new agent YAML file to the custom agents directory.

        Args:
            yaml_content: Raw YAML string supplied by the user.
            filename:     Desired filename (must end with .yaml or .yml).

        Returns:
            On success: {'success': True, 'agent_id': str, 'agent_name': str}
            On failure: {'success': False, 'error': str, 'details': list | None}
        """
        # --- filename sanity ---
        requested_name = (filename or '').replace('\\', '/')
        safe_name = requested_name.rsplit('/', 1)[-1]
        if not safe_name or safe_name != requested_name or not safe_name.endswith(('.yaml', '.yml')):
            return {
                'success': False,
                'error': "Filename must be a plain .yaml or .yml file name",
                'details': None,
            }

        # --- YAML parse ---
        try:
            raw: Any = yaml.safe_load(yaml_content)
        except yaml.YAMLError as exc:
            return {
                'success': False,
                'error': f"YAML parse error: {exc}",
                'details': None,
            }

        if not isinstance(raw, dict):
            return {
                'success': False,
                'error': "YAML root must be a mapping.",
                'details': None,
            }

        # Support both bare dicts and the 'agent:' wrapper
        agent_dict = raw.get('agent', raw)

        # --- Security + business-rule validation ---
        existing_ids = set(self._agents.keys())
        is_valid, validation_errors = agent_validator.validate_agent(
            agent_dict, existing_agent_ids=existing_ids
        )
        if not is_valid:
            return {
                'success': False,
                'error': "Agent configuration is invalid.",
                'details': validation_errors,
            }

        # --- Pydantic parse (safe — validator already confirmed schema) ---
        try:
            agent = AgentConfig.model_validate(agent_dict)
        except ValidationError as exc:
            return {
                'success': False,
                'error': "Agent configuration is invalid.",
                'details': exc.errors(),
            }

        # --- Write to disk ---
        try:
            self._custom_path.mkdir(parents=True, exist_ok=True)
            custom_root = self._custom_path.resolve()
            dest = (custom_root / safe_name).resolve()
            if custom_root not in dest.parents:
                return {
                    'success': False,
                    'error': "Filename must stay within the custom agents directory",
                    'details': None,
                }
            dest.write_text(yaml_content, encoding='utf-8')
        except OSError as exc:
            logger.error("AgentLoader: failed to write agent file '%s': %s", safe_name, exc)
            return {
                'success': False,
                'error': f"Could not save agent file: {exc}",
                'details': None,
            }

        # --- Hot-reload into cache ---
        if agent.status == 'active':
            with self._lock:
                self._agents[agent.id] = agent
                self._load_agent_knowledge(agent)

        logger.info(
            "AgentLoader: uploaded agent '%s' (%s) from file '%s'.",
            agent.id, agent.name, safe_name,
        )
        return {'success': True, 'agent_id': agent.id, 'agent_name': agent.name}

    def toggle_agent_status(self, agent_id: str, new_status: str) -> Dict[str, Any]:
        """
        Move an agent's YAML file between custom/ and disabled/ and update
        the in-memory cache accordingly.

        Args:
            agent_id:   The agent's unique id.
            new_status: 'active' (moves file to custom/) or
                        'disabled' (moves file to disabled/).

        Returns:
            {'success': True, 'agent_id': str, 'status': str} on success,
            {'success': False, 'error': str}                   on failure.
        """
        if new_status not in ('active', 'disabled'):
            return {
                'success': False,
                'error': f"Invalid status '{new_status}'. Use 'active' or 'disabled'.",
            }

        # Find the file (may be in custom/ or disabled/)
        source_file = self._find_agent_file(agent_id)
        if source_file is None:
            return {'success': False, 'error': f"Agent '{agent_id}' not found on disk."}

        if new_status == 'disabled':
            dest_dir = self._disabled_path
        else:
            dest_dir = self._custom_path

        try:
            dest_dir.mkdir(parents=True, exist_ok=True)
            dest_file = dest_dir / source_file.name
            source_file.rename(dest_file)
        except OSError as exc:
            logger.error(
                "AgentLoader: could not move '%s' to '%s': %s",
                source_file, dest_dir, exc,
            )
            return {'success': False, 'error': f"File operation failed: {exc}"}

        # Update cache
        with self._lock:
            if new_status == 'disabled':
                self._agents.pop(agent_id, None)
                logger.info("AgentLoader: agent '%s' disabled.", agent_id)
            else:
                # Re-parse and cache the re-activated agent
                agent = self._parse_agent_file(dest_file)
                if agent and agent.status == 'active':
                    self._agents[agent_id] = agent
                    self._load_agent_knowledge(agent)
                logger.info("AgentLoader: agent '%s' re-activated.", agent_id)

        return {'success': True, 'agent_id': agent_id, 'status': new_status}

    def reload_agents(self) -> None:
        """
        Full reload: clears and repopulates both caches from disk.

        Safe to call from a background thread or a Flask after_request hook.
        """
        logger.info("AgentLoader: reloading all agents.")
        self.load_all_agents()

    def list_agents(self) -> List[Dict[str, Any]]:
        """Return a summary list of all loaded active agents."""
        return [
            {
                'id': a.id,
                'name': a.name,
                'version': a.version,
                'status': a.status,
                'description': a.description,
                'capabilities': a.capabilities,
            }
            for a in self._agents.values()
        ]

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _load_from_directory(self, directory: Path) -> Dict[str, AgentConfig]:
        """
        Parse every .yaml / .yml file in *directory* and return a mapping of
        agent_id -> AgentConfig for agents whose status is 'active'.

        Files that fail to parse or fail validation are logged and skipped;
        they never cause the full load to abort.
        """
        agents: Dict[str, AgentConfig] = {}

        if not directory.exists():
            logger.debug("AgentLoader: directory '%s' does not exist, skipping.", directory)
            return agents

        for path in sorted({*directory.glob('*.yaml'), *directory.glob('*.yml')}):
            agent = self._parse_agent_file(path)
            if agent is None:
                continue
            if agent.status != 'active':
                logger.debug(
                    "AgentLoader: skipping agent '%s' (status=%s).", agent.id, agent.status
                )
                continue
            if agent.id in agents:
                logger.warning(
                    "AgentLoader: duplicate agent id '%s' in '%s'; "
                    "last file wins within a directory.",
                    agent.id, directory,
                )
            agents[agent.id] = agent
            self._load_agent_knowledge(agent)

        return agents

    def _parse_agent_file(self, path: Path) -> Optional[AgentConfig]:
        """
        Read, parse, and validate a single agent YAML file.

        Returns the validated AgentConfig, or None on any error.
        """
        try:
            raw = yaml.safe_load(path.read_text(encoding='utf-8'))
        except (OSError, yaml.YAMLError) as exc:
            logger.error("AgentLoader: could not read '%s': %s", path, exc)
            return None

        if not isinstance(raw, dict):
            logger.error("AgentLoader: '%s' is not a YAML mapping, skipping.", path)
            return None

        agent_dict = raw.get('agent', raw)

        try:
            agent = AgentConfig.model_validate(agent_dict)
            if not agent.knowledge and isinstance(agent_dict.get('knowledge'), list):
                # Preserve compatibility with Pydantic/version combinations
                # that accept the model but drop this optional list field.
                agent.knowledge = list(agent_dict['knowledge'])
            return agent
        except ValidationError as exc:
            logger.error(
                "AgentLoader: agent file '%s' failed validation:\n%s",
                path,
                exc,
            )
            return None

    def _load_agent_knowledge(self, agent: AgentConfig) -> None:
        """
        Pre-read all knowledge files referenced by *agent* into the knowledge
        cache.  Missing or unreadable files are logged but do not abort loading.

        Knowledge paths are relative to STUDIO_BASE_PATH:
            'frameworks/fraud_triangle.json'
            'procedures/fraud_investigation.md'
        """
        for rel_path in agent.knowledge:
            if rel_path in self._knowledge_cache:
                continue  # already cached from another agent

            abs_path = self._studio_base / 'skills' / rel_path
            if not abs_path.exists():
                logger.warning(
                    "AgentLoader: knowledge file '%s' referenced by agent '%s' "
                    "does not exist at '%s'.",
                    rel_path, agent.id, abs_path,
                )
                continue

            try:
                self._knowledge_cache[rel_path] = abs_path.read_text(encoding='utf-8')
                logger.debug(
                    "AgentLoader: cached knowledge '%s' (%d bytes).",
                    rel_path, len(self._knowledge_cache[rel_path]),
                )
            except OSError as exc:
                logger.error(
                    "AgentLoader: could not read knowledge file '%s': %s", abs_path, exc
                )

    def _preload_studio_skill_files(self) -> None:
        """Cache text skill files by relative path for fast agent lookups."""
        skills_root = self._studio_base / 'skills'
        if not skills_root.exists():
            return

        for path in skills_root.rglob('*'):
            if not path.is_file():
                continue
            try:
                rel_path = path.relative_to(skills_root).as_posix()
            except ValueError:
                continue
            if rel_path in self._knowledge_cache:
                continue
            try:
                self._knowledge_cache[rel_path] = path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                logger.warning("AgentLoader: skipping non-text skill file '%s'", path)
            except OSError as exc:
                logger.error("AgentLoader: could not read skill file '%s': %s", path, exc)

    def _find_agent_file(self, agent_id: str) -> Optional[Path]:
        """
        Search custom/ and disabled/ for any YAML file that contains the
        given agent id.  Returns the first match or None.
        """
        for search_dir in (self._custom_path, self._disabled_path):
            if not search_dir.exists():
                continue
            for path in sorted({*search_dir.glob('*.yaml'), *search_dir.glob('*.yml')}):
                raw = None
                try:
                    raw = yaml.safe_load(path.read_text(encoding='utf-8'))
                except (OSError, yaml.YAMLError):
                    continue
                if not isinstance(raw, dict):
                    continue
                agent_dict = raw.get('agent', raw)
                if agent_dict.get('id') == agent_id:
                    return path
        return None

    def get_knowledge(self, rel_path: str) -> Optional[str]:
        """Return cached knowledge content by its relative path, or None."""
        return self._knowledge_cache.get(rel_path)


# ---------------------------------------------------------------------------
# Module-level singleton — initialised once per process by create_app().
# ---------------------------------------------------------------------------

agent_loader = AgentLoader()
