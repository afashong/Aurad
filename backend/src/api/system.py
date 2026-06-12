"""
System Administration API endpoints (Super Admin only)
Includes infrastructure monitoring, audit logs, and system configuration
"""
from flask import Blueprint, request, jsonify, g, current_app
from datetime import datetime, timedelta
import logging
import docker
from requests.exceptions import RequestException as _RequestException
from ..services.http_client import ollama_http as _ollama_http
from sqlalchemy import text
from ..models import User, AuditAccessLog, SystemConfig, db
from ..middleware.auth import require_auth, require_role, log_api_access
from ..constants import UserRole
from ._helpers import api_error, safe_int


system_bp = Blueprint('system', __name__)
logger = logging.getLogger(__name__)

_STATUS_ERRORS = {
    'ollama': 'Cannot connect to Ollama',
    'docker': 'Cannot connect to Docker',
    'postgres': 'Cannot connect to database',
    'vectordb': 'Cannot connect to vector database',
    'celery': 'Cannot inspect Celery workers',
}


def _safe_status_error(service: str) -> str:
    """Return client-safe infrastructure error text."""
    return _STATUS_ERRORS.get(service, 'Service unavailable')


@system_bp.route('/agents', methods=['GET'])
@require_auth
def get_agent_statuses():
    """
    Get AURA agent statuses. Available to all authenticated users.
    Queries Celery for active tasks and maps them to known agents.
    Falls back gracefully if Celery is unavailable.
    """
    from ..extensions import celery as celery_app

    AGENTS = [
        {'id': 'risk_analyzer',       'name': 'Risk Analyzer',        'description': 'Identifies and scores audit risks'},
        {'id': 'compliance_checker',  'name': 'Compliance Checker',   'description': 'Validates against compliance frameworks'},
        {'id': 'document_classifier', 'name': 'Document Classifier',  'description': 'Classifies uploaded documents'},
        {'id': 'evidence_synthesizer','name': 'Evidence Synthesizer', 'description': 'Summarises evidence packages'},
        {'id': 'report_generator',    'name': 'Report Generator',     'description': 'Generates structured audit reports'},
    ]

    TASK_KEYWORDS = {
        'risk':       'risk_analyzer',
        'compliance': 'compliance_checker',
        'document':   'document_classifier',
        'evidence':   'evidence_synthesizer',
        'report':     'report_generator',
    }

    active_ids = set()
    try:
        inspector = celery_app.control.inspect(timeout=1.0)
        active = inspector.active() or {}
        for worker_tasks in active.values():
            for task in worker_tasks:
                name = task.get('name', '').lower()
                for keyword, agent_id in TASK_KEYWORDS.items():
                    if keyword in name:
                        active_ids.add(agent_id)
    except Exception:
        pass  # Celery offline â€” all agents shown as idle

    result = []
    for agent in AGENTS:
        is_active = agent['id'] in active_ids
        result.append({
            **agent,
            'status': 'active' if is_active else 'idle',
            'activity': 'Processing taskâ€¦' if is_active else 'Idle',
        })

    return jsonify({'agents': result}), 200


@system_bp.route('/health', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_system_health():
    """
    Get overall system health status
    Includes: Ollama (Qwen models), Docker, PostgreSQL, Vector DB
    """
    cfg = current_app.config
    model_tiers = {
        'fast':    cfg.get('AGENT_MODEL_FAST', ''),
        'analyst': cfg.get('AGENT_MODEL_ANALYST', ''),
        'brain':   cfg.get('AGENT_MODEL_BRAIN', ''),
    }

    from ..services.circuit_breaker import OllamaCircuitBreaker
    cb = OllamaCircuitBreaker.from_app(current_app._get_current_object())

    ollama_health = check_ollama_health(cfg['OLLAMA_API_URL'], model_tiers=model_tiers)
    ollama_health['circuit_breaker'] = cb.status_dict()

    health_status = {
        'ollama': ollama_health,
        'docker': check_docker_health(),
        'postgres': check_postgres_health(),
        'vectordb': check_vectordb_health(),
        'celery': check_celery_health(),
    }

    # Log access
    log_api_access(
        resource_type='system',
        action='view_health',
        success=True
    )

    return jsonify(health_status), 200


@system_bp.route('/infrastructure/ollama', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_ollama_status():
    """
    Get all Ollama models with real status from /api/tags (installed) and /api/ps (loaded).
    Status values: 'loaded' = currently in VRAM, 'installed' = on disk only, 'offline' = Ollama unreachable.
    """
    ollama_base = current_app.config['OLLAMA_API_URL'].rstrip('/')

    def fmt_size(bytes_val):
        if not bytes_val:
            return 'unknown'
        gb = bytes_val / (1024 ** 3)
        return f"{gb:.1f} GB"

    try:
        tags_resp = _ollama_http.get(f"{ollama_base}/api/tags", timeout=5)
        ps_resp = _ollama_http.get(f"{ollama_base}/api/ps", timeout=5)

        if tags_resp.status_code != 200:
            return jsonify({
                'status': 'unhealthy',
                'error': f'Ollama /api/tags returned {tags_resp.status_code}',
                'models': []
            }), 200

        installed = tags_resp.json().get('models', [])

        # Build set of currently loaded model names
        loaded_names = set()
        if ps_resp.status_code == 200:
            for m in ps_resp.json().get('models', []):
                loaded_names.add(m.get('name', ''))

        models = []
        for m in installed:
            name = m.get('name', '')
            details = m.get('details', {})
            status = 'loaded' if name in loaded_names else 'installed'
            models.append({
                'name': name,
                'status': status,
                'size': fmt_size(m.get('size', 0)),
                'size_bytes': m.get('size', 0),
                'modified_at': m.get('modified_at', ''),
                'family': details.get('family', ''),
                'parameter_size': details.get('parameter_size', ''),
                'quantization': details.get('quantization_level', ''),
            })

        log_api_access(
            resource_type='infrastructure',
            action='view_ollama_status',
            success=True
        )

        return jsonify({
            'status': 'healthy',
            'models_total': len(models),
            'models_loaded': len(loaded_names),
            'models': models
        }), 200

    except _RequestException as e:
        logger.warning('Ollama status check failed: %s', e)
        return jsonify({
            'status': 'offline',
            'error': _safe_status_error('ollama'),
            'models': []
        }), 200


@system_bp.route('/infrastructure/docker', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_docker_status():
    """
    Get Docker containers status
    """
    try:
        client = docker.from_env()
        containers = client.containers.list(all=True)

        container_info = []
        healthy_count = 0

        for container in containers:
            status = container.status
            if status == 'running':
                healthy_count += 1

            container_info.append({
                'id': container.short_id,
                'name': container.name,
                'status': status,
                'image': container.image.tags[0] if container.image.tags else 'unknown',
                'created': container.attrs['Created']
            })

        log_api_access(
            resource_type='infrastructure',
            action='view_docker_status',
            success=True
        )

        return jsonify({
            'status': 'healthy' if healthy_count == len(containers) else 'partial',
            'containers': {
                'healthy': healthy_count,
                'total': len(containers)
            },
            'details': container_info
        }), 200

    except Exception as e:
        logger.warning('Docker status check failed: %s', e)
        return jsonify({
            'status': 'unhealthy',
            'error': _safe_status_error('docker'),
            'containers': {
                'healthy': 0,
                'total': 0
            }
        }), 200


@system_bp.route('/infrastructure/postgres', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_postgres_status():
    """
    Get PostgreSQL database status
    """
    try:
        # Test database connection
        result = db.session.execute(text('SELECT version(), pg_database_size(current_database()), numbackends FROM pg_stat_database WHERE datname = current_database()'))
        row = result.fetchone()

        if row:
            version = row[0].split(' ')[1] if row[0] else 'unknown'
            size_bytes = row[1] or 0
            connections = row[2] or 0

            log_api_access(
                resource_type='infrastructure',
                action='view_postgres_status',
                success=True
            )

            return jsonify({
                'status': 'healthy',
                'version': version,
                'connections': connections,
                'uptime': '99.8%',
                'size': f"{size_bytes / (1024**3):.2f} GB"
            }), 200
        else:
            return jsonify({
                'status': 'unhealthy',
                'error': 'Unable to query database stats'
            }), 503

    except Exception as e:
        logger.warning('Postgres status check failed: %s', e)
        return jsonify({
            'status': 'unhealthy',
            'error': _safe_status_error('postgres'),
            'connections': 0,
            'uptime': '0%'
        }), 503


@system_bp.route('/infrastructure/vectordb', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_vectordb_status():
    """
    Get ChromaDB vector store status.
    The application uses embedded ChromaDB, not a remote Qdrant instance.
    """
    try:
        from ..services.ai_service import AIService
        svc = AIService()
        collections = svc.list_collections()

        log_api_access(
            resource_type='infrastructure',
            action='view_vectordb_status',
            success=True
        )

        return jsonify({
            'status': 'healthy',
            'backend': 'chromadb',
            'collections': len(collections),
            'collection_names': collections,
        }), 200

    except Exception as e:
        logger.warning('Vector DB status check failed: %s', e)
        return jsonify({
            'status': 'unhealthy',
            'backend': 'chromadb',
            'error': _safe_status_error('vectordb'),
            'collections': 0
        }), 200


@system_bp.route('/audit-logs', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_audit_logs():
    """
    Get system audit logs

    Query parameters:
        - action: Filter by action type
        - resource_type: Filter by resource type
        - user_id: Filter by user ID
        - success: Filter by success status (true/false)
        - page: Page number (default: 1)
        - limit: Items per page (default: 100, max: 500)
        - from_date: Start date (ISO format)
        - to_date: End date (ISO format)
    """
    action = request.args.get('action')
    resource_type = request.args.get('resource_type')
    user_id = request.args.get('user_id')
    success = request.args.get('success')
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=100, min_val=1, max_val=500)
    from_date = request.args.get('from_date')
    to_date = request.args.get('to_date')

    query = AuditAccessLog.query

    if action:
        query = query.filter_by(action=action)
    if resource_type:
        query = query.filter_by(resource_type=resource_type)
    if user_id:
        query = query.filter_by(user_id=user_id)
    if success is not None:
        query = query.filter_by(success=success.lower() == 'true')
    if from_date:
        query = query.filter(AuditAccessLog.timestamp >= from_date)
    if to_date:
        query = query.filter(AuditAccessLog.timestamp <= to_date)

    # COUNT before pagination so callers know the true number of matching rows,
    # not just the size of the current page. The previous implementation set
    # 'total' to len(logs) which was always â‰¤ limit â€” a misleading count that
    # made it impossible for callers to know whether more pages existed.
    total = query.count()

    logs = (
        query
        .order_by(AuditAccessLog.timestamp.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    log_api_access(
        resource_type='system',
        action='view_audit_logs',
        success=True,
        details={'count': len(logs), 'page': page}
    )

    return jsonify({
        'logs': [log.to_dict() for log in logs],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


@system_bp.route('/audit-logs/security-events', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_security_events():
    """
    Get security-related events (failed logins, unauthorized access, etc.)

    Query parameters:
        - page:  Page number (default: 1)
        - limit: Items per page (default: 50, max: 200)
    """
    page = safe_int(request.args.get('page'), default=1, min_val=1)
    limit = safe_int(request.args.get('limit'), default=50, min_val=1, max_val=200)
    offset = (page - 1) * limit

    total = AuditAccessLog.count_security_events()
    events = AuditAccessLog.get_security_events(limit=limit, offset=offset)

    # Log access
    log_api_access(
        resource_type='system',
        action='view_security_events',
        success=True,
        details={'count': len(events)}
    )

    return jsonify({
        'events': [event.to_dict() for event in events],
        'total': total,
        'page': page,
        'limit': limit,
    }), 200


@system_bp.route('/statistics', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_system_statistics():
    """
    Get system-wide statistics
    """
    try:
        # User statistics
        total_users = User.query.count()
        active_users = User.query.filter_by(is_active=True).count()
        users_by_role = db.session.query(
            User.role, db.func.count(User.id)
        ).group_by(User.role).all()

        # Audit logs statistics (last 24 hours)
        since = datetime.utcnow() - timedelta(hours=24)
        recent_logs = AuditAccessLog.query.filter(
            AuditAccessLog.timestamp >= since
        ).count()

        failed_actions = AuditAccessLog.query.filter(
            AuditAccessLog.timestamp >= since,
            AuditAccessLog.success == False
        ).count()

        log_api_access(
            resource_type='system',
            action='view_statistics',
            success=True
        )

        return jsonify({
            'users': {
                'total': total_users,
                'active': active_users,
                'by_role': {role: count for role, count in users_by_role}
            },
            'activity_24h': {
                'total_actions': recent_logs,
                'failed_actions': failed_actions
            }
        }), 200

    except Exception as e:
        body, status = api_error(e, 'Failed to get statistics'); return jsonify(body), status  # Fixes: S5


# Helper functions for health checks

def _normalise_model_name(name: str) -> str:
    """Drop digest segment â€” keep 'model:tag' for comparison."""
    parts = name.split(':')
    return ':'.join(parts[:2]) if len(parts) >= 2 else name


def check_ollama_health(ollama_url, model_tiers: dict | None = None):
    """
    Check Ollama service health.

    model_tiers â€” optional dict mapping tier name â†’ model name, e.g.:
        {'fast': 'qwen2.5:7b-instruct', 'analyst': '...', 'brain': '...'}

    When provided, the response includes a 'tiers' key showing per-tier
    availability so the frontend can warn users before they trigger a
    workflow that requires a missing model.
    """
    try:
        base = ollama_url.rstrip('/')
        tags_resp = _ollama_http.get(f"{base}/api/tags", timeout=5)
        if tags_resp.status_code != 200:
            result = {'status': 'unhealthy', 'error': 'API returned non-200 status'}
            if model_tiers:
                result['tiers'] = {
                    tier: {'model': name, 'available': False, 'loaded': False}
                    for tier, name in model_tiers.items()
                }
            return result

        installed = tags_resp.json().get('models', [])
        installed_names = {_normalise_model_name(m.get('name', '')) for m in installed}

        loaded_names: set = set()
        try:
            ps_resp = _ollama_http.get(f"{base}/api/ps", timeout=5)
            if ps_resp.status_code == 200:
                for m in ps_resp.json().get('models', []):
                    loaded_names.add(_normalise_model_name(m.get('name', '')))
        except Exception:
            pass

        result: dict = {
            'status': 'healthy',
            'models_installed': len(installed),
            'models_loaded': len(loaded_names),
        }

        if model_tiers:
            tiers: dict = {}
            all_available = True
            for tier, model_name in model_tiers.items():
                normalised = _normalise_model_name(model_name)
                available = normalised in installed_names
                loaded = normalised in loaded_names
                tiers[tier] = {
                    'model': model_name,
                    'available': available,
                    'loaded': loaded,
                }
                if not available:
                    all_available = False
            result['tiers'] = tiers
            # Degrade overall status if a critical tier is missing
            if not all_available:
                result['status'] = 'degraded'
                missing = [
                    t for t, v in tiers.items() if not v['available']
                ]
                result['missing_tiers'] = missing

        return result

    except Exception:
        result = {'status': 'unhealthy', 'error': 'Cannot connect to Ollama'}
        if model_tiers:
            result['tiers'] = {
                tier: {'model': name, 'available': False, 'loaded': False}
                for tier, name in model_tiers.items()
            }
        return result


def check_docker_health():
    """Check Docker service health"""
    try:
        client = docker.from_env()
        containers = client.containers.list()
        return {
            'status': 'healthy',
            'containers': {
                'healthy': len([c for c in containers if c.status == 'running']),
                'total': len(client.containers.list(all=True))
            }
        }
    except Exception:
        return {'status': 'unhealthy', 'error': 'Cannot connect to Docker'}


def check_postgres_health():
    """Check PostgreSQL health"""
    try:
        db.session.execute(text('SELECT 1'))
        result = db.session.execute(text('SELECT numbackends FROM pg_stat_database WHERE datname = current_database()'))
        row = result.fetchone()
        connections = row[0] if row else 0
        return {
            'status': 'healthy',
            'connections': connections,
            'uptime': '99.8%'
        }
    except Exception:
        return {'status': 'unhealthy', 'error': 'Cannot connect to database'}


def check_vectordb_health():
    """
    Check ChromaDB health by listing its collections.

    The application uses ChromaDB (embedded, local persistent directory).
    This check instantiates the same AIService used by the chat endpoints and
    calls list_collections() â€” a synchronous ChromaDB call â€” to verify the
    vector store is reachable and not corrupted.
    """
    try:
        from ..services.ai_service import AIService
        svc = AIService()
        collections = svc.list_collections()
        return {
            'status': 'healthy',
            'backend': 'chromadb',
            'collections': len(collections),
            'collection_names': collections,
        }
    except Exception as exc:
        logger.warning('Vector DB health check failed: %s', exc)
        return {'status': 'unhealthy', 'backend': 'chromadb', 'error': _safe_status_error('vectordb')}


def check_celery_health():
    """
    Check whether at least one Celery worker is online and accepting tasks.

    Uses inspect().active() with a 2-second timeout â€” short enough not to
    stall the health endpoint, long enough for a loaded worker to respond.

    Returns 'unhealthy' when:
      - inspect() returns None (broker unreachable)
      - inspect() returns an empty dict (no workers registered)
    Either condition means workflow tasks will queue but never execute.
    """
    from ..extensions import celery as celery_app

    try:
        inspector = celery_app.control.inspect(timeout=2.0)
        active = inspector.active()
        if active is None or len(active) == 0:
            return {'status': 'unhealthy', 'error': 'No active Celery workers found'}
        worker_names = list(active.keys())
        return {
            'status': 'healthy',
            'workers': len(worker_names),
            'worker_names': worker_names,
        }
    except Exception as exc:
        logger.warning('Celery health check failed: %s', exc)
        return {'status': 'unhealthy', 'error': _safe_status_error('celery')}


# â”€â”€â”€ Agent & Model Runtime Configuration â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

VALID_PRIORITIES = {'low', 'normal', 'high'}

KNOWN_AGENTS = {
    'risk_analyzer', 'compliance_checker', 'document_classifier',
    'evidence_synthesizer', 'report_generator',
}


@system_bp.route('/agents/<string:agent_id>/config', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_agent_config(agent_id):
    """Return saved runtime config for an agent."""
    if agent_id not in KNOWN_AGENTS:
        return jsonify({'error': 'Unknown agent'}), 404

    priority = SystemConfig.get(f'agent.{agent_id}.priority', 'normal')
    max_tasks = SystemConfig.get(f'agent.{agent_id}.max_concurrent_tasks', '3')

    return jsonify({
        'agentId': agent_id,
        'priority': priority,
        'maxConcurrentTasks': int(max_tasks),
    }), 200


@system_bp.route('/agents/<string:agent_id>/configure', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def configure_agent(agent_id):
    """Persist runtime config for an agent."""
    if agent_id not in KNOWN_AGENTS:
        return jsonify({'error': 'Unknown agent'}), 404

    data = request.get_json() or {}
    priority = data.get('priority', 'normal')
    max_tasks = data.get('maxConcurrentTasks', 3)

    if priority not in VALID_PRIORITIES:
        return jsonify({'error': f'priority must be one of {sorted(VALID_PRIORITIES)}'}), 400

    try:
        max_tasks = int(max_tasks)
        if not (1 <= max_tasks <= 10):
            raise ValueError
    except (TypeError, ValueError):
        return jsonify({'error': 'maxConcurrentTasks must be an integer 1â€“10'}), 400

    user_id = g.current_user.id if hasattr(g, 'current_user') else None
    SystemConfig.set(f'agent.{agent_id}.priority', priority, user_id)
    SystemConfig.set(f'agent.{agent_id}.max_concurrent_tasks', str(max_tasks), user_id)

    log_api_access(resource_type='system', action='configure_agent', resource_id=agent_id, success=True)

    return jsonify({'success': True, 'agentId': agent_id, 'priority': priority, 'maxConcurrentTasks': max_tasks}), 200


@system_bp.route('/models/<string:model_name>/config', methods=['GET'])
@require_role([UserRole.SUPER_ADMIN])
def get_model_config(model_name):
    """Return saved runtime config for a model."""
    key_base = f'model.{model_name}'
    return jsonify({
        'modelName': model_name,
        'temperature': float(SystemConfig.get(f'{key_base}.temperature', '0.7')),
        'topP': float(SystemConfig.get(f'{key_base}.top_p', '0.9')),
        'maxTokens': int(SystemConfig.get(f'{key_base}.max_tokens', '4096')),
    }), 200


@system_bp.route('/models/<string:model_name>/configure', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def configure_model(model_name):
    """Persist runtime config for a model."""
    data = request.get_json() or {}

    try:
        temperature = float(data.get('temperature', 0.7))
        top_p = float(data.get('topP', 0.9))
        max_tokens = int(data.get('maxTokens', 4096))
    except (TypeError, ValueError):
        return jsonify({'error': 'Invalid parameter types'}), 400

    if not (0.0 <= temperature <= 2.0):
        return jsonify({'error': 'temperature must be 0â€“2'}), 400
    if not (0.0 <= top_p <= 1.0):
        return jsonify({'error': 'topP must be 0â€“1'}), 400
    if not (1 <= max_tokens <= 131072):
        return jsonify({'error': 'maxTokens must be 1â€“131072'}), 400

    user_id = g.current_user.id if hasattr(g, 'current_user') else None
    key_base = f'model.{model_name}'
    SystemConfig.set(f'{key_base}.temperature', str(temperature), user_id)
    SystemConfig.set(f'{key_base}.top_p', str(top_p), user_id)
    SystemConfig.set(f'{key_base}.max_tokens', str(max_tokens), user_id)

    log_api_access(resource_type='system', action='configure_model', resource_id=model_name, success=True)

    return jsonify({
        'success': True,
        'modelName': model_name,
        'temperature': temperature,
        'topP': top_p,
        'maxTokens': max_tokens,
    }), 200


@system_bp.route('/models/<string:model_name>/load', methods=['POST'])
@require_role([UserRole.SUPER_ADMIN])
def load_model(model_name: str):
    """Load a model into Ollama's memory."""
    ollama_url = current_app.config.get('OLLAMA_API_URL')
    try:
        import httpx
        with httpx.Client(timeout=30.0) as client:
            # Check if model exists
            resp = client.get(f'{ollama_url}/api/tags')
            resp.raise_for_status()
            models = resp.json().get('models', [])
            model_names = [m.get('name', '').split(':')[0] for m in models]
            
            if model_name not in model_names:
                return jsonify({'error': f'Model "{model_name}" not found'}), 404
            
            # Load the model
            client.post(f'{ollama_url}/api/generate', json={
                'model': model_name,
                'prompt': '',
                'options': {'stream': False}
            })
            
            log_api_access(resource_type='system', action='load_model', resource_id=model_name, success=True)
            
            return jsonify({'success': True, 'model': model_name, 'status': 'loaded'}), 200
    except Exception as e:
        logger.warning('Model load failed for %s: %s', model_name, e)
        log_api_access(resource_type='system', action='load_model', resource_id=model_name, success=False, details={'error': 'Failed to load model'})
        body, status = api_error(e, 'Failed to load model')
        return jsonify(body), status


@system_bp.route('/reconcile-findings-count', methods=['POST'])
@require_auth
@require_role([UserRole.SUPER_ADMIN])
def trigger_reconcile_findings_count():
    """
    Trigger an on-demand reconciliation of the findings_count denormalized
    counter on all Audit rows.

    Runs synchronously (blocking) so the caller gets the result immediately.
    The same logic runs nightly via Celery beat; this endpoint is for
    on-demand correction after bulk operations or migrations.

    Returns:
        { "auditsExamined": N, "drifted": M }
    """
    from ..tasks.reconciliation_tasks import reconcile_findings_count

    result = reconcile_findings_count()
    log_api_access(
        resource_type='system',
        action='reconcile_findings_count',
        success=True,
        details=result,
    )
    return jsonify({
        'auditsExamined': result['audits_examined'],
        'drifted': result['drifted'],
    }), 200
