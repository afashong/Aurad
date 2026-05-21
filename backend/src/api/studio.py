"""
Skills & Agents Studio API — internal/legacy management endpoints.

This blueprint (prefix: /api/v1/studio) is the original internal management
API for the agent runtime. It is NOT called by the Skills & Agents Studio UI.

The UI uses the dedicated blueprints instead:
  /api/v1/agents  (routes/agents.py) — full CRUD, logs, config, role-gated
  /api/v1/skills  (routes/skills.py) — skill file management, download

ROLE NOTE: This blueprint allows AUDIT_HEAD to upload and toggle agents.
           routes/agents.py restricts mutations to SUPER_ADMIN only.
           These are intentionally different — this blueprint is for
           programmatic/internal use; agents.py is for the UI.

Endpoints (all require auth):
  GET    /api/v1/studio/agents                  List active agents
  GET    /api/v1/studio/agents/<id>             Get single agent config
  GET    /api/v1/studio/agents/trigger          Find agents by trigger
  POST   /api/v1/studio/agents/upload           Upload agent YAML
  PATCH  /api/v1/studio/agents/<id>/status      Enable / disable agent
  POST   /api/v1/studio/agents/reload           Full reload from disk
  GET    /api/v1/studio/knowledge               Get cached knowledge file
"""

from flask import Blueprint, current_app, g, jsonify, request

from ..middleware.auth import require_auth, require_role
from ..constants import UserRole

studio_bp = Blueprint('studio', __name__)


def _loader():
    """Return the AgentLoader instance attached to the current app."""
    return current_app.agent_loader


# ---------------------------------------------------------------------------
# Read endpoints
# ---------------------------------------------------------------------------

@studio_bp.route('/agents', methods=['GET'])
@require_auth
def list_agents():
    """List all currently loaded active agents."""
    return jsonify(_loader().list_agents()), 200


@studio_bp.route('/agents/<agent_id>', methods=['GET'])
@require_auth
def get_agent(agent_id: str):
    """Retrieve a single agent's full configuration by id."""
    agent = _loader().get_agent(agent_id)
    if agent is None:
        return jsonify({'error': f"Agent '{agent_id}' not found."}), 404
    return jsonify(agent.model_dump()), 200


@studio_bp.route('/agents/trigger', methods=['GET'])
@require_auth
def find_agents_for_trigger():
    """
    Find agents that match a trigger.

    Query params:
        type  - trigger type  (document_type | audit_type | keyword)
        value - trigger value (case-insensitive)
    """
    trigger_type = request.args.get('type', '').strip()
    trigger_value = request.args.get('value', '').strip()

    if not trigger_type or not trigger_value:
        return jsonify({'error': "'type' and 'value' query parameters are required."}), 400

    agents = _loader().find_agents_for_trigger(trigger_type, trigger_value)
    return jsonify([a.model_dump() for a in agents]), 200


# ---------------------------------------------------------------------------
# Mutating endpoints — SUPER_ADMIN / AUDIT_HEAD only
# ---------------------------------------------------------------------------

@studio_bp.route('/agents/upload', methods=['POST'])
@require_auth
@require_role([UserRole.SUPER_ADMIN, UserRole.AUDIT_HEAD])
def upload_agent():
    """
    Upload a new agent YAML definition.

    Expects a multipart/form-data request with a single file field named 'file'.
    The file must be a valid YAML document conforming to the AgentConfig schema.
    """
    if 'file' not in request.files:
        return jsonify({'error': "No file provided. Send a 'file' field in form-data."}), 400

    file = request.files['file']
    if not file.filename:
        return jsonify({'error': "File has no filename."}), 400

    yaml_content = file.read().decode('utf-8', errors='replace')
    result = _loader().upload_agent(yaml_content, file.filename)

    if result['success']:
        return jsonify(result), 201
    return jsonify(result), 422


@studio_bp.route('/agents/<agent_id>/status', methods=['PATCH'])
@require_auth
@require_role([UserRole.SUPER_ADMIN, UserRole.AUDIT_HEAD])
def toggle_agent_status(agent_id: str):
    """
    Enable or disable an agent.

    Body (JSON): { "status": "active" | "disabled" }
    """
    body = request.get_json(silent=True) or {}
    new_status = body.get('status', '').strip()

    if new_status not in ('active', 'disabled'):
        return jsonify({'error': "'status' must be 'active' or 'disabled'."}), 400

    result = _loader().toggle_agent_status(agent_id, new_status)
    if result['success']:
        return jsonify(result), 200
    return jsonify(result), 404 if 'not found' in result.get('error', '') else 422


@studio_bp.route('/agents/reload', methods=['POST'])
@require_auth
@require_role([UserRole.SUPER_ADMIN])
def reload_agents():
    """
    Trigger a full reload of all agents from disk.

    Useful after manually editing files on the server. Under normal usage
    uploading via the API reloads automatically.
    """
    _loader().reload_agents()
    agents = _loader().list_agents()
    return jsonify({
        'message': 'Agents reloaded successfully.',
        'count': len(agents),
        'agents': agents,
    }), 200


# ---------------------------------------------------------------------------
# Knowledge / skills inspection
# ---------------------------------------------------------------------------

@studio_bp.route('/knowledge', methods=['GET'])
@require_auth
def get_knowledge():
    """
    Return the cached content of a knowledge file.

    Query param: path - relative path within the skills directory
                        e.g. 'frameworks/fraud_triangle.json'
    """
    rel_path = request.args.get('path', '').strip()
    if not rel_path:
        return jsonify({'error': "'path' query parameter is required."}), 400

    content = _loader().get_knowledge(rel_path)
    if content is None:
        return jsonify({'error': f"Knowledge file '{rel_path}' not found in cache."}), 404

    return jsonify({'path': rel_path, 'content': content}), 200
