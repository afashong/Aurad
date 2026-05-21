"""
Skills Management API — Skills & Agents Studio

Skills are knowledge files (JSON frameworks, Markdown procedures, JSON templates)
stored in the studio volume under skills/{frameworks,procedures,templates}/.
Agents reference them by relative path, e.g. "frameworks/iso27001_controls.json".

Endpoints:
  GET    /api/v1/skills                   List all skills grouped by type
  GET    /api/v1/skills/<skill_path>      Get raw file content
  POST   /api/v1/skills/upload            Upload a new skill file
  DELETE /api/v1/skills/<skill_path>      Delete a skill (blocked if in use)

Access control:
  audit_head  — read-only (list, get)
  super_admin — full access (all endpoints)

Path format:
  skill_path is always <subdir>/<filename>, e.g. "frameworks/iso27001_controls.json"
  The subdir must be one of: frameworks, procedures, templates
"""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

# Allow imports relative to the backend src package when loaded from routes/.
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

from flask import Blueprint, current_app, g, request, send_file
from src.api.responses import created, error, ok, paginated
from src.middleware.auth import log_api_access, require_auth, require_role
from src.constants import UserRole
from src.services.agent_loader import agent_loader

skills_bp = Blueprint('skills', __name__)

_READ_ROLES  = [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]
_WRITE_ROLES = [UserRole.SUPER_ADMIN]

# Skills subdirectory names — canonical ordering for the grouped list response
_SUBDIRS: list[str] = ['frameworks', 'procedures', 'templates']

# Extension → MIME type mapping used for response headers
_EXT_MIME: dict[str, str] = {
    '.json': 'application/json',
    '.md':   'text/markdown; charset=utf-8',
}

_ALLOWED_EXTENSIONS: frozenset[str] = frozenset(_EXT_MIME)

_MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB

# Only printable ASCII, hyphens, underscores, and dots in filenames.
# Rejects shell metacharacters, spaces, and unicode homoglyphs.
_SAFE_FILENAME_RE = re.compile(r'^[A-Za-z0-9_\-]+\.(json|md)$')


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _skills_root() -> Path:
    return Path(current_app.config['SKILLS_PATH'])


def _resolve_skill_path(skill_path: str) -> tuple[Path, str] | None:
    """
    Validate and resolve a caller-supplied skill_path to an absolute Path.

    Returns (abs_path, subdir) or None if the path is unsafe / not in an
    allowed subdirectory.

    Defence-in-depth:
      1. Reject any component containing '..' outright.
      2. Split exactly into <subdir>/<filename>; reject deeper nesting.
      3. Verify the resolved path is strictly under the skills root
         (guards against symlink attacks and OS-specific quirks).
    """
    # Step 1 — reject obvious traversal sequences before any OS calls
    if '..' in skill_path or skill_path.startswith('/'):
        return None

    parts = Path(skill_path).parts
    if len(parts) != 2:
        return None  # must be exactly subdir/filename

    subdir, filename = parts

    if subdir not in _SUBDIRS:
        return None

    # Step 2 — safe filename characters only
    if not _SAFE_FILENAME_RE.match(filename):
        return None

    # Step 3 — resolve and confirm containment under skills root
    skills_root = _skills_root()
    candidate = (skills_root / subdir / filename).resolve()
    try:
        candidate.relative_to(skills_root.resolve())
    except ValueError:
        return None  # path escapes the skills root

    return candidate, subdir


def _skill_metadata(path: Path, subdir: str) -> dict:
    """Build a metadata dict for a single skill file."""
    stat = path.stat()
    ext  = path.suffix.lower()
    return {
        'path':          f'{subdir}/{path.name}',
        'name':          path.stem,
        'filename':      path.name,
        'subdir':        subdir,
        'type':          _subdir_to_type(subdir, ext),
        'extension':     ext,
        'size_bytes':    stat.st_size,
        'last_modified': datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
    }


def _subdir_to_type(subdir: str, ext: str) -> str:
    if subdir == 'frameworks':
        return 'framework'
    if subdir == 'procedures':
        return 'procedure'
    if subdir == 'templates':
        return 'template'
    return 'unknown'


def _agents_referencing(skill_path: str) -> list[str]:
    """
    Return a list of agent IDs whose knowledge list includes *skill_path*.

    skill_path must already be in normalised form: "subdir/filename.ext"
    """
    referencing: list[str] = []
    for summary in agent_loader.list_agents():
        agent = agent_loader.get_agent(summary['id'])
        if agent and skill_path in agent.knowledge:
            referencing.append(agent.id)
    return referencing


def _sanitize_filename(raw: str) -> str:
    """
    Strip path components, normalise unicode to NFC, and replace any character
    that is not in _SAFE_FILENAME_RE's allowed set with an underscore.
    """
    # Take only the final component — discard any directory prefix the client sent
    name = Path(raw).name
    # Normalise unicode (NFC) so accented chars are consistently represented
    name = unicodedata.normalize('NFC', name)
    # Replace unsafe characters
    stem, _, suffix = name.rpartition('.')
    stem = re.sub(r'[^A-Za-z0-9_\-]', '_', stem)
    suffix = suffix.lower()
    return f'{stem}.{suffix}' if stem else name


# ---------------------------------------------------------------------------
# GET /skills
# ---------------------------------------------------------------------------

@skills_bp.route('', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def list_skills():
    """List all skill files grouped by type.

    Query params:
      type    — filter to one type: framework | procedure | template
      page    — page number (default 1)
      limit   — page size across all types (default 50, max 200)
    """
    type_filter = request.args.get('type')
    page  = max(1, int(request.args.get('page',  1)))
    limit = min(200, max(1, int(request.args.get('limit', 50))))

    skills_root = _skills_root()
    grouped: dict[str, list[dict]] = {s: [] for s in _SUBDIRS}
    all_skills: list[dict] = []

    for subdir in _SUBDIRS:
        subdir_path = skills_root / subdir
        if not subdir_path.exists():
            continue
        for fpath in sorted(subdir_path.iterdir()):
            if not fpath.is_file():
                continue
            if fpath.suffix.lower() not in _ALLOWED_EXTENSIONS:
                continue
            meta = _skill_metadata(fpath, subdir)
            grouped[subdir].append(meta)
            all_skills.append(meta)

    if type_filter:
        type_to_subdir = {'framework': 'frameworks', 'procedure': 'procedures', 'template': 'templates'}
        target = type_to_subdir.get(type_filter)
        if not target:
            return error(
                f'Unknown type "{type_filter}". Use: framework, procedure, template',
                status_code=400,
            )
        all_skills = grouped.get(target, [])

    total = len(all_skills)
    start = (page - 1) * limit
    page_items = all_skills[start : start + limit]

    return paginated(
        'skills',
        page_items,
        total,
        page,
        limit,
        extra={
            'counts': {s: len(v) for s, v in grouped.items()},
        },
    )


# ---------------------------------------------------------------------------
# GET /skills/<skill_path>
# ---------------------------------------------------------------------------

@skills_bp.route('/<path:skill_path>', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def get_skill(skill_path: str):
    """Return the raw content of a skill file.

    skill_path: e.g. "frameworks/iso27001_controls.json"
    """
    resolved = _resolve_skill_path(skill_path)
    if resolved is None:
        return error('Invalid or disallowed skill path', status_code=400)

    abs_path, subdir = resolved

    if not abs_path.exists():
        return error('Skill not found', status_code=404)

    try:
        content = abs_path.read_text(encoding='utf-8')
    except OSError as exc:
        return error(f'Could not read skill file: {exc}', status_code=500)

    ext = abs_path.suffix.lower()

    # For JSON skills, parse and return as structured data so the caller
    # does not have to double-decode a JSON-in-JSON string.
    if ext == '.json':
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as exc:
            return error(f'Skill file contains invalid JSON: {exc}', status_code=500)
        return ok({
            'path':     skill_path,
            'type':     _subdir_to_type(subdir, ext),
            'content':  parsed,
            'metadata': _skill_metadata(abs_path, subdir),
        })

    # Markdown and other text skills — return as a plain string
    return ok({
        'path':     skill_path,
        'type':     _subdir_to_type(subdir, ext),
        'content':  content,
        'metadata': _skill_metadata(abs_path, subdir),
    })


# ── GET /skills/<skill_path>/download ────────────────────────────────────────

@skills_bp.route('/<path:skill_path>/download', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def download_skill(skill_path: str):
    """Serve a skill file as a browser download attachment.

    skill_path: e.g. "frameworks/iso27001_controls.json"
    """
    resolved = _resolve_skill_path(skill_path)
    if resolved is None:
        return error('Invalid or disallowed skill path', status_code=400)

    abs_path, _ = resolved
    if not abs_path.exists():
        return error('Skill not found', status_code=404)

    return send_file(abs_path, as_attachment=True, download_name=abs_path.name)


# ---------------------------------------------------------------------------
# POST /skills/upload
# ---------------------------------------------------------------------------

@skills_bp.route('/upload', methods=['POST'])
@require_auth
@require_role(_WRITE_ROLES)
def upload_skill():
    """Upload a new skill file to the appropriate skills subdirectory.

    Accepts multipart/form-data with fields:
      file    — the skill file (.json or .md)
      subdir  — target subdirectory: frameworks | procedures | templates

    Or application/json body:
      {
        "subdir":   "frameworks",
        "filename": "my_framework.json",
        "content":  "{ ... }"
      }
    """
    user = g.current_user

    # ── Parse input ──────────────────────────────────────────────────────────
    if request.content_type and 'multipart/form-data' in request.content_type:
        if 'file' not in request.files:
            return error('No file part in request', status_code=400)
        f = request.files['file']
        if not f.filename:
            return error('No file selected', status_code=400)

        raw_filename = f.filename
        subdir       = request.form.get('subdir', '').strip()
        file_bytes   = f.read()

        if len(file_bytes) > _MAX_FILE_BYTES:
            return error(f'File exceeds the 5 MB size limit', status_code=413)

        try:
            content_str = file_bytes.decode('utf-8')
        except UnicodeDecodeError:
            return error('File must be valid UTF-8', status_code=422)

    else:
        body = request.get_json(silent=True) or {}
        raw_filename = body.get('filename', '')
        subdir       = body.get('subdir', '').strip()
        content_str  = body.get('content', '')

        if not raw_filename or not content_str:
            return error('filename and content are required', status_code=400)

        if len(content_str.encode('utf-8')) > _MAX_FILE_BYTES:
            return error('Content exceeds the 5 MB size limit', status_code=413)

    # ── Validate subdir ──────────────────────────────────────────────────────
    if subdir not in _SUBDIRS:
        return error(
            f'subdir must be one of: {", ".join(_SUBDIRS)}',
            status_code=400,
        )

    # ── Sanitize and validate filename ───────────────────────────────────────
    filename = _sanitize_filename(raw_filename)
    ext      = Path(filename).suffix.lower()

    if ext not in _ALLOWED_EXTENSIONS:
        return error(
            f'Unsupported file extension "{ext}". Allowed: .json, .md',
            status_code=422,
        )

    if not _SAFE_FILENAME_RE.match(filename):
        return error(
            'Filename contains disallowed characters. '
            'Use letters, digits, hyphens, and underscores only.',
            status_code=422,
        )

    # ── Validate content ─────────────────────────────────────────────────────
    if ext == '.json':
        try:
            json.loads(content_str)
        except json.JSONDecodeError as exc:
            return error(f'Invalid JSON: {exc}', status_code=422)

    # UTF-8 validity is guaranteed at decode time above for multipart;
    # for JSON body the str is already unicode — no additional check needed.

    # ── Resolve destination path and confirm containment ─────────────────────
    skill_path = f'{subdir}/{filename}'
    resolved   = _resolve_skill_path(skill_path)
    if resolved is None:
        return error('Computed skill path failed security validation', status_code=400)

    abs_path, _ = resolved
    already_exists = abs_path.exists()

    # ── Write to disk ─────────────────────────────────────────────────────────
    try:
        abs_path.parent.mkdir(parents=True, exist_ok=True)
        abs_path.write_text(content_str, encoding='utf-8')
    except OSError as exc:
        log_api_access(
            resource_type='skill',
            action='upload',
            success=False,
            details={'error': str(exc), 'skill_path': skill_path},
        )
        return error(f'Could not save skill file: {exc}', status_code=500)

    log_api_access(
        resource_type='skill',
        resource_id=skill_path,
        action='upload',
        success=True,
        details={
            'skill_path':  skill_path,
            'overwritten': already_exists,
            'size_bytes':  len(content_str.encode('utf-8')),
            'uploaded_by': user.username,
        },
    )

    return created({
        'skill': _skill_metadata(abs_path, subdir),
        'overwritten': already_exists,
    })


# ---------------------------------------------------------------------------
# DELETE /skills/<skill_path>
# ---------------------------------------------------------------------------

@skills_bp.route('/<path:skill_path>', methods=['DELETE'])
@require_auth
@require_role(_WRITE_ROLES)
def delete_skill(skill_path: str):
    """Delete a skill file.

    Blocked with HTTP 409 if any active agent references the skill in its
    knowledge list — remove the reference from the agent first.
    """
    user = g.current_user

    resolved = _resolve_skill_path(skill_path)
    if resolved is None:
        return error('Invalid or disallowed skill path', status_code=400)

    abs_path, subdir = resolved

    if not abs_path.exists():
        return error('Skill not found', status_code=404)

    # ── Referential integrity check ──────────────────────────────────────────
    using_agents = _agents_referencing(skill_path)
    if using_agents:
        return error(
            f'Skill is referenced by {len(using_agents)} active agent(s): '
            + ', '.join(using_agents)
            + '. Remove the knowledge reference from those agents before deleting.',
            details={'agents': using_agents},
            status_code=409,
        )

    # ── Delete ────────────────────────────────────────────────────────────────
    try:
        abs_path.unlink()
    except OSError as exc:
        log_api_access(
            resource_type='skill',
            action='delete',
            success=False,
            details={'error': str(exc), 'skill_path': skill_path},
        )
        return error(f'Could not delete skill file: {exc}', status_code=500)

    log_api_access(
        resource_type='skill',
        resource_id=skill_path,
        action='delete',
        success=True,
        details={'deleted_by': user.username, 'subdir': subdir},
    )

    return ok({'deleted': skill_path})
