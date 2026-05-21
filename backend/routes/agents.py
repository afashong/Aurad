"""
Agent Management API — Skills & Agents Studio

Endpoints:
  GET    /api/v1/agents                       List all agents (core + custom)
  GET    /api/v1/agents/<agent_id>            Get single agent config
  GET    /api/v1/agents/<agent_id>/config     Get agent config in UI-friendly shape
  PATCH  /api/v1/agents/<agent_id>/config     Update agent model/prompt settings
  POST   /api/v1/agents/upload                Upload and validate a new agent YAML
  POST   /api/v1/agents/<agent_id>/toggle     Enable or disable an agent
  DELETE /api/v1/agents/<agent_id>            Soft-delete (move to disabled/)
  GET    /api/v1/agents/<agent_id>/logs       Admin action history for an agent

Access control:
  audit_head  — read-only (list, get, logs)
  super_admin — full access (all endpoints)
"""
from __future__ import annotations

import os
import sys

# Allow imports relative to the backend src package when this blueprint is
# loaded from the routes/ directory (one level above src/).
_BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BACKEND_ROOT not in sys.path:
    sys.path.insert(0, _BACKEND_ROOT)

import yaml
from flask import Blueprint, request, g
from src.middleware.auth import require_auth, require_role, log_api_access
from src.constants import UserRole
from src.models.audit_access_log import AuditAccessLog
from src.models.agent_execution_log import AgentExecutionLog
from src.api.responses import ok, created, error, paginated
from src.services.agent_loader import agent_loader

agents_bp = Blueprint('agents', __name__)

_READ_ROLES  = [UserRole.AUDIT_HEAD, UserRole.SUPER_ADMIN]
_WRITE_ROLES = [UserRole.SUPER_ADMIN]


# ── GET /agents ───────────────────────────────────────────────────────────────

@agents_bp.route('', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def list_agents():
    """List all active agents (core and custom).

    Query params:
      domain   — filter by domain membership
      page     — page number (default 1)
      limit    — page size (default 20, max 100)
    """
    domain_filter = request.args.get('domain')
    page  = max(1, int(request.args.get('page',  1)))
    limit = min(100, max(1, int(request.args.get('limit', 20))))

    all_agents = agent_loader.list_agents()

    if domain_filter:
        all_agents = [a for a in all_agents if domain_filter in a.get('domains', [])]

    total = len(all_agents)
    start = (page - 1) * limit
    page_items = all_agents[start : start + limit]

    return paginated('agents', page_items, total, page, limit)


# ── GET /agents/<agent_id> ────────────────────────────────────────────────────

@agents_bp.route('/<agent_id>', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def get_agent(agent_id):
    """Return the full configuration for a single agent."""
    agent = agent_loader.get_agent(agent_id)
    if not agent:
        return error('Agent not found', status_code=404)

    return ok(agent.model_dump())


# ── GET /agents/<agent_id>/config ─────────────────────────────────────────────

@agents_bp.route('/<agent_id>/config', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def get_agent_config(agent_id):
    """Return agent configuration in the UI-friendly shape expected by AgentConfig.

    Maps the YAML-backed AgentConfig Pydantic model to the camelCase shape
    consumed by the Skills & Agents Studio frontend.
    """
    agent = agent_loader.get_agent(agent_id)
    if not agent:
        return error('Agent not found', status_code=404)

    # Determine agent type by checking whether a custom file exists on disk
    agent_type = 'custom' if agent_loader._find_agent_file(agent_id) else 'core'

    # Flatten all trigger values into a simple list
    trigger_events = [v for t in agent.triggers for v in t.value]

    # Build trigger list in UI shape
    triggers = [
        {'event': f'{t.type}:{v}', 'condition': None, 'description': None}
        for t in agent.triggers
        for v in t.value
    ]

    # Map tools list to {name, enabled} objects
    tools = [{'name': t, 'description': None, 'enabled': True} for t in agent.tools]

    # Map knowledge paths to loaded-skill shape
    def _skill_type_from_path(path: str) -> str:
        if path.startswith('frameworks/'):
            return 'framework'
        if path.startswith('templates/'):
            return 'template'
        return 'procedure'

    loaded_skills = [
        {
            'id': path,
            'name': os.path.splitext(os.path.basename(path))[0].replace('_', ' ').title(),
            'filename': os.path.basename(path),
            'skillType': _skill_type_from_path(path),
        }
        for path in agent.knowledge
    ]

    config = {
        'agentId':            agent.id,
        'name':               agent.name,
        'version':            agent.version,
        'author':             agent.author,
        'type':               agent_type,
        'status':             agent.status,
        'description':        agent.description or '',
        'triggers':           triggers,
        'triggerEvents':      trigger_events,
        'systemPrompt':       agent.system_prompt,
        'tools':              tools,
        'capabilities':       agent.capabilities,
        'loadedSkills':       loaded_skills,
        'stats': {
            'totalExecutions':    0,
            'successRate':        0,
            'avgExecutionTimeMs': 0,
            'lastUsed':           None,
        },
        'modelConfig': {
            'temperature': agent.model.temperature,
            'maxTokens':   agent.model.max_tokens,
            'topP':        agent.model.top_p,
            'model':       agent.model.name,
        },
        'confidenceThreshold': 0.7,
        'maxRetries':          3,
        'timeoutMs':           agent.performance.timeout_seconds * 1000,
        'extraConfig':         {},
    }

    return ok({'config': config})


# ── PATCH /agents/<agent_id>/config ───────────────────────────────────────────

@agents_bp.route('/<agent_id>/config', methods=['PATCH'])
@require_auth
@require_role(_WRITE_ROLES)
def update_agent_config(agent_id):
    """Update a custom agent's model settings and/or system prompt.

    Core agents are read-only — use POST /upload to create a custom override.

    Accepted body fields (all optional):
      systemPrompt        — new system prompt text
      modelConfig         — { temperature, maxTokens, topP, model }
      timeoutMs           — timeout in milliseconds (stored as timeout_seconds)
    """
    user = g.current_user
    body = request.get_json(silent=True) or {}

    agent = agent_loader.get_agent(agent_id)
    if not agent:
        return error('Agent not found', status_code=404)

    # Only custom agents can be edited in-place
    agent_file = agent_loader._find_agent_file(agent_id)
    if agent_file is None:
        return error(
            'Core agents are read-only. Upload a custom override via POST /agents/upload.',
            status_code=403,
        )

    # Read current YAML from disk
    try:
        raw = yaml.safe_load(agent_file.read_text(encoding='utf-8'))
    except (OSError, yaml.YAMLError) as exc:
        return error(f'Could not read agent file: {exc}', status_code=500)

    # Navigate to the agent dict (handle optional 'agent:' wrapper)
    agent_dict = raw.get('agent', raw) if isinstance(raw, dict) else {}

    # Apply updates
    if 'systemPrompt' in body and isinstance(body['systemPrompt'], str):
        agent_dict['system_prompt'] = body['systemPrompt']

    if 'modelConfig' in body and isinstance(body['modelConfig'], dict):
        mc = body['modelConfig']
        model_dict = agent_dict.setdefault('model', {})
        if 'temperature' in mc:
            model_dict['temperature'] = float(mc['temperature'])
        if 'maxTokens' in mc:
            model_dict['max_tokens'] = int(mc['maxTokens'])
        if 'topP' in mc:
            model_dict['top_p'] = float(mc['topP'])
        if 'model' in mc:
            model_dict['name'] = str(mc['model'])

    if 'timeoutMs' in body:
        perf = agent_dict.setdefault('performance', {})
        perf['timeout_seconds'] = max(10, int(body['timeoutMs']) // 1000)

    # Write updated YAML back to disk
    try:
        # Preserve the original 'agent:' wrapper if it was present
        if 'agent' in raw:
            raw['agent'] = agent_dict
            out_dict = raw
        else:
            out_dict = agent_dict
        agent_file.write_text(yaml.dump(out_dict, default_flow_style=False, allow_unicode=True), encoding='utf-8')
    except OSError as exc:
        return error(f'Could not write agent file: {exc}', status_code=500)

    # Hot-reload the updated agent
    agent_loader.reload_agents()

    log_api_access(
        resource_type='agent',
        resource_id=agent_id,
        action='config_update',
        success=True,
        details={'updated_fields': list(body.keys()), 'updated_by': user.username},
    )

    return ok({'agent_id': agent_id, 'status': 'updated'})


# ── POST /agents/upload ───────────────────────────────────────────────────────

@agents_bp.route('/upload', methods=['POST'])
@require_auth
@require_role(_WRITE_ROLES)
def upload_agent():
    """Upload a new agent YAML file.

    Accepts either:
      • multipart/form-data  — a file field named 'file'
      • application/x-yaml or text/plain — raw YAML body
    """
    user = g.current_user

    if request.content_type and 'multipart/form-data' in request.content_type:
        if 'file' not in request.files:
            return error('No file part in request', status_code=400)
        f = request.files['file']
        if not f.filename:
            return error('No file selected', status_code=400)
        if not f.filename.endswith(('.yaml', '.yml')):
            return error('Only .yaml / .yml files are accepted', status_code=400)
        yaml_content = f.read().decode('utf-8')
        filename = f.filename
    else:
        yaml_content = request.get_data(as_text=True)
        if not yaml_content:
            return error('Empty request body', status_code=400)
        filename = request.args.get('filename', 'uploaded_agent.yaml')
        if not filename.endswith(('.yaml', '.yml')):
            filename += '.yaml'

    result = agent_loader.upload_agent(yaml_content, filename)

    if not result.get('success'):
        log_api_access(
            resource_type='agent',
            action='upload',
            success=False,
            details={
                'error': result.get('error'),
                'validation_errors': result.get('details'),
                'filename': filename,
            },
        )
        status_code = 422 if result.get('details') else 400
        return error(
            result.get('error', 'Agent upload failed'),
            details={'errors': result.get('details')} if result.get('details') else None,
            status_code=status_code,
        )

    agent_id = result['agent_id']
    agent = agent_loader.get_agent(agent_id)

    log_api_access(
        resource_type='agent',
        resource_id=agent_id,
        action='upload',
        success=True,
        details={'filename': filename, 'agent_name': result.get('agent_name'), 'uploaded_by': user.username},
    )

    payload = agent.model_dump() if agent else {'id': agent_id, 'name': result.get('agent_name')}
    return created({
        'success':    True,
        'agent_id':   agent_id,
        'agent_name': result.get('agent_name'),
        'agent':      payload,
    })


# ── POST /agents/<agent_id>/toggle ────────────────────────────────────────────

@agents_bp.route('/<agent_id>/toggle', methods=['POST'])
@require_auth
@require_role(_WRITE_ROLES)
def toggle_agent(agent_id):
    """Enable or disable an agent.

    Body (JSON):
      { "status": "active" | "disabled" }
    """
    user = g.current_user
    body = request.get_json(silent=True) or {}
    new_status = body.get('status')

    if new_status not in ('active', 'disabled'):
        return error('status must be "active" or "disabled"', status_code=400)

    result = agent_loader.toggle_agent_status(agent_id, new_status)

    if not result.get('success'):
        err_msg = result.get('error', 'Toggle failed')
        if 'not found' in err_msg.lower():
            return error(err_msg, status_code=404)
        return error(err_msg, status_code=500)

    log_api_access(
        resource_type='agent',
        resource_id=agent_id,
        action='toggle',
        success=True,
        details={'new_status': new_status, 'changed_by': user.username},
    )

    return ok({'agent_id': agent_id, 'status': new_status})


# ── DELETE /agents/<agent_id> ─────────────────────────────────────────────────

@agents_bp.route('/<agent_id>', methods=['DELETE'])
@require_auth
@require_role(_WRITE_ROLES)
def delete_agent(agent_id):
    """Soft-delete an agent by moving its YAML file to the disabled/ directory.

    Core agents cannot be deleted; use POST /<id>/toggle to disable them instead.
    """
    user = g.current_user

    cached_agent = agent_loader.get_agent(agent_id)
    result = agent_loader.toggle_agent_status(agent_id, 'disabled')

    if not result.get('success'):
        err_msg = result.get('error', 'Delete failed')
        if 'not found' in err_msg.lower():
            # Agent is in memory but not in custom/disabled → it's a core agent
            if cached_agent:
                return error(
                    'Core agents cannot be deleted. Use POST /<id>/toggle to disable.',
                    status_code=403,
                )
            return error(err_msg, status_code=404)
        return error(err_msg, status_code=500)

    log_api_access(
        resource_type='agent',
        resource_id=agent_id,
        action='delete',
        success=True,
        details={'deleted_by': user.username, 'disposition': 'moved_to_disabled'},
    )

    return ok({'agent_id': agent_id, 'status': 'disabled'})


# ── GET /agents/<agent_id>/logs ───────────────────────────────────────────────

@agents_bp.route('/<agent_id>/logs', methods=['GET'])
@require_auth
@require_role(_READ_ROLES)
def get_agent_logs(agent_id):
    """Return admin action history for a specific agent.

    Returns AuditAccessLog entries shaped to match the AgentExecutionLog
    interface consumed by the AgentLogsViewer component.

    Query params:
      action  — filter by action (upload, toggle, delete, config_update)
      page    — page number (default 1)
      limit   — page size (default 20, max 100)
    """
    page  = max(1, int(request.args.get('page',  1)))
    limit = min(100, max(1, int(request.args.get('limit', 20))))

    # ── Primary: real AI execution traces from AgentExecutionLog ──────────────
    exec_query = AgentExecutionLog.query.filter(
        AgentExecutionLog.agent_id == agent_id,
    )

    trigger_filter = request.args.get('trigger_type')
    if trigger_filter:
        exec_query = exec_query.filter(AgentExecutionLog.trigger_type == trigger_filter)

    exec_total = exec_query.count()

    if exec_total > 0:
        exec_logs = (
            exec_query
            .order_by(AgentExecutionLog.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )
        return paginated('logs', [log.to_dict() for log in exec_logs], exec_total, page, limit)

    # ── Fallback: admin action trail from AuditAccessLog (studio YAML agents) ─
    # Studio YAML agent IDs (e.g. "audit-planner-001") are never orchestrator
    # agent IDs, so they won't have AgentExecutionLog rows. Instead show the
    # admin events (upload, toggle, config_update) as a best-effort log trail.
    admin_query = AuditAccessLog.query.filter(
        AuditAccessLog.resource_type == 'agent',
        AuditAccessLog.resource_id   == agent_id,
    )

    action_filter = request.args.get('action')
    if action_filter:
        admin_query = admin_query.filter(AuditAccessLog.action == action_filter)

    total = admin_query.count()
    logs  = (
        admin_query
        .order_by(AuditAccessLog.timestamp.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    def _shape_admin(log) -> dict:
        return {
            'id':              log.id,
            'agentId':         agent_id,
            'triggerType':     'admin_action',
            'triggerValue':    log.action,
            'inputData':       log.details,
            'outputData':      None,
            'success':         log.success,
            'errorMessage':    log.error_message,
            'executionTimeMs': 0,
            'createdAt':       log.timestamp.isoformat() if log.timestamp else None,
        }

    return paginated('logs', [_shape_admin(log) for log in logs], total, page, limit)
