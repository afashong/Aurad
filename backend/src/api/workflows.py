"""
Async workflow API endpoints.

POST /api/workflows/run            — enqueue a workflow, returns task_id immediately
GET  /api/workflows/status/<id>    — poll task state + result
GET  /api/workflows/list           — list available workflow types and dynamic planning info
"""
from flask import Blueprint, request, jsonify, g
from celery.result import AsyncResult
from threading import Lock

from ..middleware.auth import require_auth
from ..extensions import celery
from ..tasks.workflow_tasks import run_workflow_task
from ..agents.orchestrator import AgentOrchestrator

workflows_bp = Blueprint('workflows', __name__)

# Cached template list — reading orchestrator templates makes no LLM calls.
_TEMPLATES = None
_TEMPLATES_LOCK = Lock()


def _get_templates() -> list:
    global _TEMPLATES
    if _TEMPLATES is None:
        with _TEMPLATES_LOCK:
            if _TEMPLATES is None:
                _TEMPLATES = AgentOrchestrator().get_available_workflows()['templates']
    return _TEMPLATES


@workflows_bp.route('/run', methods=['POST'])
@require_auth
def enqueue_workflow():
    """
    Enqueue a workflow for async execution.

    Template workflow:
        {
            "workflow_type": "WF-AUDIT-ISO27001-001",
            "payload": { ... },
            "audit_id": "AUDIT-2026-001"
        }

    Dynamic (LLM-planned) workflow:
        {
            "workflow_type": "auto",
            "payload": {
                "task_description": "Run a fraud anomaly scan on the Q1 transaction logs",
                ...
            },
            "audit_id": "AUDIT-2026-001"
        }

    Returns 202 with task_id for polling:
        {
            "task_id": "celery-uuid",
            "status": "queued",
            "workflow_type": "...",
            "poll_url": "/api/workflows/status/<task_id>"
        }
    """
    data = request.get_json()
    if not data:
        return jsonify({'error': 'Request body required'}), 400

    workflow_type = data.get('workflow_type')
    if not workflow_type:
        return jsonify({'error': 'workflow_type is required'}), 400

    payload = data.get('payload', {})
    templates = _get_templates()

    # Validate: must be a known template OR "auto" / any type with task_description
    is_template = workflow_type in templates
    is_dynamic = not is_template

    if is_dynamic and not payload.get('task_description'):
        return jsonify({
            'error': (
                f"Unknown workflow type '{workflow_type}'. "
                "Either use a known template or provide 'task_description' in the payload "
                "for dynamic AI-planned execution."
            ),
            'available_templates': templates,
            'dynamic_usage': "Set workflow_type to 'auto' and include task_description in payload",
        }), 400

    created_by = g.current_user.username if hasattr(g, 'current_user') else None

    task = run_workflow_task.delay(
        workflow_type=workflow_type,
        payload=payload,
        audit_id=data.get('audit_id'),
        created_by=created_by,
    )

    return jsonify({
        'task_id': task.id,
        'status': 'queued',
        'workflow_type': workflow_type,
        'mode': 'template' if is_template else 'dynamic',
        'poll_url': f'/api/workflows/status/{task.id}',
    }), 202


@workflows_bp.route('/status/<task_id>', methods=['GET'])
@require_auth
def get_workflow_status(task_id):
    """
    Poll workflow task status and result.

    States: PENDING | STARTED | SUCCESS | FAILURE

    Returns:
        {
            "task_id": "...",
            "status": "STARTED" | "SUCCESS" | "FAILURE" | "PENDING",
            "meta": { ... }     # present while STARTED
            "result": { ... }   # present on SUCCESS or FAILURE
        }
    """
    result = AsyncResult(task_id, app=celery)

    response = {'task_id': task_id, 'status': result.state}

    if result.state == 'STARTED':
        response['meta'] = result.info

    elif result.state == 'SUCCESS':
        response['result'] = result.result

    elif result.state == 'FAILURE':
        response['error'] = str(result.result)

    return jsonify(response), 200


@workflows_bp.route('/list', methods=['GET'])
@require_auth
def list_workflows():
    """List available workflow templates and dynamic planning info."""
    return jsonify(AgentOrchestrator().get_available_workflows()), 200
