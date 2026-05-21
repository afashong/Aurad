"""
AURA Skills & Agents Studio — Initialisation Script

Runs at container startup (before gunicorn). Idempotent: safe to execute on
every boot. Never overwrites files that already exist so user customisations
made through the Studio UI or direct volume edits are preserved.

Responsibilities:
  1. Create the studio directory tree if it is absent.
  2. Seed core agents and default skills from the image-baked defaults if the
     target locations are empty.
  3. Set filesystem permissions (755 dirs, 644 files).
  4. Write README.md files into directories that have none.
  5. Log every action at INFO; skip-existing entries at DEBUG.

Environment variables:
  STUDIO_PATH           Target studio root  (default: /app/studio)
  STUDIO_DEFAULTS_PATH  Source defaults dir (default: <repo>/studio_defaults)

Exit codes:
  0 — success
  1 — unexpected error (logged; container start is not blocked)

Usage:
  python scripts/init_studio.py
  python -m scripts.init_studio
"""

from __future__ import annotations

import logging
import os
import shutil
import stat
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format='[init_studio] %(levelname)s %(message)s',
    stream=sys.stdout,
)
log = logging.getLogger('init_studio')

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

# The mounted studio volume (or local dev equivalent)
STUDIO_PATH = Path(os.getenv('STUDIO_PATH', '/app/studio'))

# Defaults baked into the Docker image alongside this script
_SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULTS_PATH = Path(
    os.getenv('STUDIO_DEFAULTS_PATH', str(_SCRIPT_DIR.parent / 'studio_defaults'))
)

# ---------------------------------------------------------------------------
# Directory tree
# ---------------------------------------------------------------------------

REQUIRED_DIRS: list[str] = [
    'agents/core',
    'agents/custom',
    'agents/disabled',
    'skills/frameworks',
    'skills/procedures',
    'skills/templates',
    'prompts/system_prompts',
    'prompts/task_prompts',
]

# README content for each directory.  Key = relative path from STUDIO_PATH.
README_CONTENT: dict[str, str] = {
    'agents': (
        "# Agents\n\n"
        "AI agent definitions for the Skills & Agents Studio.\n\n"
        "- `core/`     — Built-in agents. Do not edit; copy to `custom/` to override.\n"
        "- `custom/`   — User-uploaded agents. Drop a valid YAML here to activate.\n"
        "- `disabled/` — Move a file here to deactivate an agent without deleting it.\n"
    ),
    'agents/core': (
        "# Core Agents\n\n"
        "Built-in agents shipped with AURA. Read-only.\n"
        "To override, copy the file to `../custom/` with the same `id`.\n"
    ),
    'agents/custom': (
        "# Custom Agents\n\n"
        "User-defined agents. Any `.yaml` or `.yml` file placed here is loaded\n"
        "automatically within the next polling cycle (default: 30 s).\n\n"
        "Naming convention: `<domain>_<function>_agent.yaml`\n"
    ),
    'agents/disabled': (
        "# Disabled Agents\n\n"
        "Inactive agents. Files here are ignored by the loader.\n"
        "Move a file back to `../custom/` or `../core/` to reactivate it.\n"
    ),
    'skills': (
        "# Skills\n\n"
        "Knowledge packages loaded by agents at runtime.\n\n"
        "- `frameworks/`  — Compliance frameworks (JSON)\n"
        "- `procedures/`  — Audit procedures (Markdown)\n"
        "- `templates/`   — Output templates (JSON)\n"
    ),
    'skills/frameworks': (
        "# Compliance Frameworks\n\n"
        "JSON files defining control frameworks (ISO 27001, COBIT, COSO, etc.).\n"
        "Naming convention: `<standard>_<year>.json`\n"
    ),
    'skills/procedures': (
        "# Audit Procedures\n\n"
        "Markdown files containing step-by-step audit procedures.\n"
        "Naming convention: `<domain>_<procedure_name>.md`\n"
    ),
    'skills/templates': (
        "# Output Templates\n\n"
        "JSON templates for reports, findings, and workpapers.\n"
        "Naming convention: `<output_type>_<variant>.json`\n"
    ),
    'prompts': (
        "# Prompts\n\n"
        "Reusable prompt files hot-loaded by agents at runtime.\n\n"
        "- `system_prompts/` — Identity and behaviour prompts.\n"
        "- `task_prompts/`   — Task-specific focused prompts.\n"
    ),
    'prompts/system_prompts': (
        "# System Prompts\n\n"
        "Identity prompts injected at the start of every agent session.\n"
        "Naming convention: `<agent_id>_system.txt`\n"
    ),
    'prompts/task_prompts': (
        "# Task Prompts\n\n"
        "Single-purpose prompts for specific audit tasks.\n"
        "Use `{{variable}}` for placeholders the backend substitutes at runtime.\n"
        "Naming convention: `<task_name>.txt`\n"
    ),
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_dir(path: Path) -> bool:
    """Create *path* and all parents. Returns True if created, False if existed."""
    if path.exists():
        log.debug("Directory already exists: %s", path)
        return False
    path.mkdir(parents=True, exist_ok=True)
    log.info("Created directory: %s", path)
    return True


def _write_readme(directory: Path, content: str) -> bool:
    """Write README.md into *directory* only if one does not already exist."""
    readme = directory / 'README.md'
    if readme.exists():
        log.debug("README already exists: %s", readme)
        return False
    readme.write_text(content, encoding='utf-8')
    log.info("Wrote README: %s", readme)
    return True


def _copy_file(src: Path, dest: Path) -> bool:
    """
    Copy *src* to *dest* only if *dest* does not already exist.

    Returns True if the file was copied, False if it was skipped.
    Never overwrites an existing file — preserves user customisations.
    """
    if dest.exists():
        log.debug("File already exists, skipping: %s", dest)
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)
    log.info("Seeded default file: %s", dest)
    return True


def _copy_directory_tree(src_dir: Path, dest_dir: Path) -> tuple[int, int]:
    """
    Recursively copy all files from *src_dir* into *dest_dir*.

    Skips files that already exist at the destination.
    Returns (files_copied, files_skipped).
    """
    copied = skipped = 0
    if not src_dir.exists():
        log.debug("Defaults source does not exist, skipping: %s", src_dir)
        return 0, 0

    for src_file in sorted(src_dir.rglob('*')):
        if not src_file.is_file():
            continue
        relative = src_file.relative_to(src_dir)
        dest_file = dest_dir / relative
        if _copy_file(src_file, dest_file):
            copied += 1
        else:
            skipped += 1

    return copied, skipped


def _set_permissions(path: Path) -> None:
    """
    Recursively apply 755 to directories and 644 to files under *path*.

    Skips silently on platforms or filesystems where chmod is unavailable
    (e.g. Windows NTFS bind mounts) rather than raising an error.
    """
    try:
        for item in path.rglob('*'):
            try:
                if item.is_dir():
                    item.chmod(stat.S_IRWXU | stat.S_IRGRP | stat.S_IXGRP |
                               stat.S_IROTH | stat.S_IXOTH)  # 755
                else:
                    item.chmod(stat.S_IRUSR | stat.S_IWUSR |
                               stat.S_IRGRP | stat.S_IROTH)   # 644
            except OSError:
                pass  # bind-mounted NTFS or read-only filesystem — skip silently
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def init_studio(
    studio_path: Path = STUDIO_PATH,
    defaults_path: Path = DEFAULTS_PATH,
) -> bool:
    """
    Initialise the studio directory structure.

    Args:
        studio_path:   Target root (the mounted volume).
        defaults_path: Source of default agents and skills (baked into image).

    Returns:
        True on success, False if a fatal error occurred.
    """
    log.info("=" * 60)
    log.info("AURA Studio initialisation starting")
    log.info("Target  : %s", studio_path)
    log.info("Defaults: %s", defaults_path)
    log.info("=" * 60)

    dirs_created = files_copied = files_skipped = readmes_written = 0

    try:
        # ── Step 1: Directory structure ───────────────────────────────────────
        log.info("Step 1/4 — Ensuring directory structure...")
        for rel in REQUIRED_DIRS:
            if _make_dir(studio_path / rel):
                dirs_created += 1

        # ── Step 2: Seed default agents ───────────────────────────────────────
        log.info("Step 2/4 — Seeding default core agents...")
        src_agents = defaults_path / 'agents' / 'core'
        dest_agents = studio_path / 'agents' / 'core'
        copied, skipped = _copy_directory_tree(src_agents, dest_agents)
        files_copied += copied
        files_skipped += skipped
        if not src_agents.exists():
            log.warning(
                "Default agents source not found at '%s'. "
                "Core agents will not be seeded. "
                "Ensure studio_defaults/ is present in the Docker image.",
                src_agents,
            )

        # ── Step 3: Seed default skills ───────────────────────────────────────
        log.info("Step 3/4 — Seeding default skills...")
        for skill_subdir in ('frameworks', 'procedures', 'templates'):
            src = defaults_path / 'skills' / skill_subdir
            dest = studio_path / 'skills' / skill_subdir
            copied, skipped = _copy_directory_tree(src, dest)
            files_copied += copied
            files_skipped += skipped

        # ── Step 4: README files ──────────────────────────────────────────────
        log.info("Step 4/4 — Writing README files...")
        for rel_path, content in README_CONTENT.items():
            if _write_readme(studio_path / rel_path, content):
                readmes_written += 1

        # ── Permissions ───────────────────────────────────────────────────────
        _set_permissions(studio_path)

    except Exception as exc:
        log.exception("Unexpected error during studio initialisation: %s", exc)
        return False

    # ── Summary ───────────────────────────────────────────────────────────────
    log.info("=" * 60)
    log.info("Studio initialisation complete.")
    log.info("  Directories created : %d", dirs_created)
    log.info("  Files seeded        : %d", files_copied)
    log.info("  Files already exist : %d (skipped)", files_skipped)
    log.info("  READMEs written     : %d", readmes_written)
    log.info("=" * 60)
    return True


if __name__ == '__main__':
    success = init_studio()
    sys.exit(0 if success else 1)
