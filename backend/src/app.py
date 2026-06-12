"""
AURA Backend API
Flask application with role-based access control
"""
# Fixes: A1 — all imports consolidated at top (PEP 8 E402 compliance)
import logging
import os
import re
import secrets
import uuid

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_migrate import Migrate
from sqlalchemy import text

from .config import config
from .constants import UserRole
from .models import db
from .api import (
    auth_bp, audits_bp, users_bp, reports_bp, system_bp, integrations_bp,
    chat_bp, findings_bp, forma_bp, docs_bp, meetings_bp, templates_bp,
    doc_requests_bp, fieldwork_bp, learning_bp, documentation_bp,
)
from .api.workflows import workflows_bp
from .api.evidence import evidence_bp
from .api.webhooks import webhooks_bp
from .services.email_service import EmailService
from .extensions import limiter, socketio
from .celery_app import make_celery

_startup_log = logging.getLogger(__name__)

# Strip dynamic path segments so Prometheus labels don't explode with UUID/int cardinality.
# /api/v1/audits/83839cf4-... → /api/v1/audits/{id}
# /api/v1/users/42            → /api/v1/users/{id}
_UUID_RE = re.compile(
    r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', re.IGNORECASE
)
_INT_SEGMENT_RE = re.compile(r'(?<=/)\d+(?=/|$)')


def _normalize_path(path: str) -> str:
    path = _UUID_RE.sub('{id}', path)
    path = _INT_SEGMENT_RE.sub('{id}', path)
    return path


_CSRF_MUTATING_METHODS = {'POST', 'PUT', 'PATCH', 'DELETE'}


def _has_bearer_authorization() -> bool:
    auth_header = request.headers.get('Authorization', '')
    parts = auth_header.split()
    return len(parts) == 2 and parts[0].lower() == 'bearer' and bool(parts[1])


def _is_cookie_authenticated_write() -> bool:
    if request.method not in _CSRF_MUTATING_METHODS:
        return False
    if request.method == 'OPTIONS':
        return False
    # Bearer-token clients are not vulnerable to browser CSRF because a hostile
    # origin cannot attach the Authorization header.
    if _has_bearer_authorization():
        return False
    return bool(request.cookies.get('aura_token') or request.cookies.get('aura_refresh'))


def _validate_csrf_header() -> bool:
    cookie_token = request.cookies.get('aura_csrf', '')
    header_token = request.headers.get('X-CSRF-Token', '')
    if not cookie_token or not header_token:
        return False
    return secrets.compare_digest(cookie_token, header_token)


# ── Structured logging ────────────────────────────────────────────────────────

class _CorrelationIdFilter(logging.Filter):
    """Injects correlation_id into every log record.

    In a Flask request context the value comes from flask.g.
    In a Celery worker context it comes from the shared thread-local in extensions.
    Outside both (startup, CLI) it defaults to '-'.
    """
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            from flask import g
            record.correlation_id = getattr(g, 'correlation_id', '-')
        except RuntimeError:
            from .extensions import correlation_id_ctx
            record.correlation_id = getattr(correlation_id_ctx, 'current', '-')
        try:
            from .services.redaction import redact_obj, redact_text
            record.msg = redact_text(record.msg)
            if record.args:
                if isinstance(record.args, tuple):
                    record.args = tuple(redact_obj(arg) for arg in record.args)
                elif isinstance(record.args, dict):
                    record.args = redact_obj(record.args)
                else:
                    record.args = redact_obj(record.args)
        except Exception:
            pass
        return True


def _configure_json_logging(app: Flask) -> None:
    """Switch the root logger to structured JSON output in non-debug environments.

    Uses python-json-logger so every log line is a machine-parseable JSON object
    ready for ingestion into ELK, Splunk, or CloudWatch without pre-processing.
    Call sites use the standard logging API unchanged.
    """
    if app.config.get('DEBUG'):
        return  # plain-text is fine in dev; JSON in dev hinders readability
    try:
        from pythonjsonlogger import jsonlogger
    except ImportError:
        _startup_log.warning('python-json-logger not installed — plain-text logging active')
        return

    fmt = jsonlogger.JsonFormatter(
        '%(asctime)s %(name)s %(levelname)s %(correlation_id)s %(message)s'
    )
    handler = logging.StreamHandler()
    handler.setFormatter(fmt)
    handler.addFilter(_CorrelationIdFilter())

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    # Prevent Flask's built-in logger from adding a second handler
    app.logger.handlers = []
    app.logger.propagate = True


def _init_sentry(app: Flask, config_name: str) -> None:
    """Initialise Sentry error aggregation if SENTRY_DSN is configured.

    No-ops silently when the DSN is absent so development environments are
    unaffected.  Both Flask requests and Celery tasks are instrumented.
    """
    dsn = os.getenv('SENTRY_DSN', '')
    if not dsn:
        return
    try:
        import sentry_sdk
        from sentry_sdk.integrations.flask import FlaskIntegration
        from sentry_sdk.integrations.celery import CeleryIntegration
        from sentry_sdk.integrations.sqlalchemy import SqlalchemyIntegration
        sentry_sdk.init(
            dsn=dsn,
            integrations=[FlaskIntegration(), CeleryIntegration(), SqlalchemyIntegration()],
            traces_sample_rate=float(os.getenv('SENTRY_TRACES_SAMPLE_RATE', '0.05')),
            environment=config_name,
            send_default_pii=False,
        )
        _startup_log.info('Sentry error reporting initialised (environment=%s)', config_name)
    except ImportError:
        _startup_log.warning('sentry-sdk not installed — error aggregation disabled')


def _check_ollama_models(app):
    """
    Verify that all three configured model tiers are present in Ollama.

    Called once inside create_app() after all extensions are initialised.
    Logs a WARNING for each missing model so ops staff are alerted on startup.
    Never raises — a missing model is not fatal at boot; it only becomes an
    error when the first workflow using that tier executes.

    Pre-requisite for operators:
        ollama pull qwen2.5:7b-instruct
        ollama pull qwen2.5:14b-instruct
        ollama pull qwen2.5:32b-instruct
    (or the values of AGENT_MODEL_FAST / AGENT_MODEL_ANALYST / AGENT_MODEL_BRAIN)
    """
    ollama_url = app.config.get('OLLAMA_API_URL', '').rstrip('/')
    required_models = {
        'AGENT_MODEL_FAST':    app.config.get('AGENT_MODEL_FAST', ''),
        'AGENT_MODEL_ANALYST': app.config.get('AGENT_MODEL_ANALYST', ''),
        'AGENT_MODEL_BRAIN':   app.config.get('AGENT_MODEL_BRAIN', ''),
    }

    try:
        from .services.http_client import default_http as _http
        resp = _http.get(f"{ollama_url}/api/tags", timeout=5)
        if resp.status_code != 200:
            _startup_log.warning(
                'Ollama model check skipped — /api/tags returned HTTP %d. '
                'Ensure Ollama is running at %s.',
                resp.status_code, ollama_url,
            )
            return

        # Ollama returns names like "qwen2.5:7b-instruct" or
        # "qwen2.5:7b-instruct:latest". Normalise to "name:tag" for comparison.
        installed_names = set()
        for m in resp.json().get('models', []):
            name = m.get('name', '')
            # Drop any third segment (digest) — keep "model:tag" only.
            parts = name.split(':')
            installed_names.add(':'.join(parts[:2]) if len(parts) >= 2 else name)

        for config_key, model_name in required_models.items():
            if not model_name:
                continue
            parts = model_name.split(':')
            lookup = ':'.join(parts[:2]) if len(parts) >= 2 else model_name
            if lookup not in installed_names:
                _startup_log.warning(
                    'Ollama model not found: %s (configured as %s=%s). '
                    'Run: ollama pull %s',
                    model_name, config_key, model_name, model_name,
                )

    except Exception as exc:
        _startup_log.warning(
            'Ollama model check skipped — could not reach %s: %s. '
            'Workflows will fail until Ollama is available.',
            ollama_url, exc,
        )


def create_app(config_name=None):
    """Application factory"""

    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config[config_name])

    # Trust exactly one upstream proxy (Nginx). Without this, request.remote_addr
    # is always the Nginx container IP, breaking per-IP rate limits and audit logs.
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Sentry must be initialised before any other extension so it can capture
    # errors that occur during extension setup.
    _init_sentry(app, config_name)

    # Safety guard — mock auth must never run in production.
    # ProductionConfig hard-codes USE_MOCK_AUTH=False, but this assertion
    # catches any accidental override (e.g. an env var set on the wrong server).
    if app.config.get('FLASK_ENV') == 'production' and app.config.get('USE_MOCK_AUTH'):
        raise RuntimeError(
            "FATAL: USE_MOCK_AUTH=True is set but FLASK_ENV=production. "
            "Mock authentication is a development-only facility and must "
            "never be enabled in a production deployment. "
            "Unset USE_MOCK_AUTH (or set it to False) and restart."
        )

    # Warn loudly in development when webhook secrets have not been rotated.
    # (Production raises ValueError at import time via _require_secret().)
    _INSECURE_DEFAULT = 'change-me-in-production'
    _secret_keys = (
        'ADERM_WEBHOOK_SECRET',
        'PRERAT_WEBHOOK_SECRET',
        'FORMA_WEBHOOK_SECRET',
        'INTEGRATION_SHARED_SECRET',
    )
    if app.config.get('FLASK_ENV') != 'production':
        import logging as _logging
        _sec_log = _logging.getLogger(__name__)
        for _k in _secret_keys:
            if app.config.get(_k) == _INSECURE_DEFAULT:
                _sec_log.warning(
                    'SECURITY WARNING: %s is still set to the insecure default. '
                    'Override it in .env before connecting external services.', _k
                )

    # Initialize extensions
    db.init_app(app)
    CORS(app, origins=app.config['CORS_ORIGINS'], supports_credentials=True)
    migrate = Migrate(app, db)
    EmailService.init_app(app)
    limiter.init_app(app)
    make_celery(app)
    socketio.init_app(
        app,
        cors_allowed_origins=app.config.get('CORS_ORIGINS', '*'),
        message_queue=app.config.get('CELERY_BROKER_URL'),
        async_mode='eventlet',
        namespace='/aura',
        logger=False,
        engineio_logger=False,
    )

    # Switch to structured JSON logging (no-ops in DEBUG mode).
    _configure_json_logging(app)

    # ── Correlation ID ────────────────────────────────────────────────────────
    # Inject a UUID per request so log lines from Flask, Celery, and Ollama
    # calls can all be correlated back to the originating HTTP request.
    # Clients may send X-Correlation-ID to preserve their own trace ID.
    @app.before_request
    def _inject_correlation_id():
        from flask import g, request as _req
        from .extensions import correlation_id_ctx
        raw = _req.headers.get('X-Correlation-ID', '')
        cid = raw if re.fullmatch(r'[a-zA-Z0-9\-]{1,64}', raw) else str(uuid.uuid4())
        g.correlation_id = cid
        # Also store in the thread-local so Celery's before_task_publish
        # signal can read it from the same thread that called apply_async().
        correlation_id_ctx.current = cid

    @app.after_request
    def _propagate_correlation_id(response):
        from flask import g
        cid = getattr(g, 'correlation_id', '')
        if cid:
            response.headers['X-Correlation-ID'] = cid
        return response

    # ── SLI Metrics Recording ───────────────────────────────────────────────────
    # Records request duration + total request count per endpoint for Prometheus.
    # Paths are normalised (UUIDs/ints → {id}) to avoid label cardinality explosion.
    @app.after_request
    def _record_sli_metrics(response):
        from flask import g, request
        import time
        try:
            from .telemetry import get_metrics
            metrics = get_metrics()
            if not metrics:
                return response
            endpoint = _normalize_path(request.path or 'unknown')
            method = request.method
            status = str(response.status_code)
            if 'http_requests' in metrics:
                metrics['http_requests'].labels(
                    method=method, endpoint=endpoint, status=status
                ).inc()
            if 'request_duration' in metrics and hasattr(g, 'request_start_time'):
                duration = time.time() - g.request_start_time
                metrics['request_duration'].labels(
                    method=method, endpoint=endpoint
                ).observe(duration)
        except Exception:
            pass  # Metrics are best-effort — never break a request
        return response

    @app.before_request
    def _start_request_timer():
        from flask import g, request
        import time
        g.request_start_time = time.time()

    @app.before_request
    def _enforce_cookie_csrf():
        if not _is_cookie_authenticated_write():
            return None
        if _validate_csrf_header():
            return None
        return jsonify({'error': 'Missing or invalid CSRF token'}), 403

    # ── Prometheus metrics ────────────────────────────────────────────────────
    # Exposes /metrics for Prometheus scraping (request counts, latencies,
    # in-flight requests).  Opt-in via PROMETHEUS_METRICS_ENABLED=true so the
    # endpoint is not accidentally exposed before an IP allowlist is in place.
    if os.getenv('PROMETHEUS_METRICS_ENABLED', 'false').lower() == 'true':
        try:
            from prometheus_flask_exporter import PrometheusMetrics
            PrometheusMetrics(app, path='/metrics', group_by='endpoint')
            _startup_log.info('Prometheus /metrics endpoint enabled')
        except ImportError:
            _startup_log.warning('prometheus-flask-exporter not installed — /metrics disabled')

    # Warn if any configured Ollama model tiers are not yet pulled.
    # This runs at startup so ops staff see the gap immediately in the logs
    # rather than discovering it at the moment the first workflow fires.
    _check_ollama_models(app)

    # Register blueprints under /api/v1/ (canonical versioned path).
    # Satellite apps (ADERM, PreRat, ARat, Forma) and the frontend must use
    # the /api/v1/ prefix.  A backward-compat redirect from /api/<path> →
    # /api/v1/<path> is registered below so existing integrations continue
    # working during the migration window.
    _V1 = '/api/v1'
    app.register_blueprint(auth_bp,         url_prefix=f'{_V1}/auth')
    app.register_blueprint(audits_bp,       url_prefix=f'{_V1}/audits')
    app.register_blueprint(users_bp,        url_prefix=f'{_V1}/users')
    app.register_blueprint(reports_bp,      url_prefix=f'{_V1}/reports')
    app.register_blueprint(system_bp,       url_prefix=f'{_V1}/system')
    app.register_blueprint(integrations_bp, url_prefix=f'{_V1}/integrations')
    # Satellite-app webhook receivers at /webhooks/<app>/<event> — no /api/v1/ prefix.
    # ADERM and PreRat backends call these directly via host.docker.internal:5000.
    app.register_blueprint(webhooks_bp, url_prefix='/webhooks')
    app.register_blueprint(workflows_bp,    url_prefix=f'{_V1}/workflows')
    app.register_blueprint(chat_bp,         url_prefix=f'{_V1}/chat')
    app.register_blueprint(findings_bp,     url_prefix=f'{_V1}/findings')
    app.register_blueprint(forma_bp,        url_prefix=f'{_V1}/forma')
    app.register_blueprint(docs_bp,         url_prefix=f'{_V1}/docs')
    app.register_blueprint(meetings_bp,           url_prefix=f'{_V1}/meetings')
    app.register_blueprint(evidence_bp,           url_prefix=f'{_V1}/evidence')
    app.register_blueprint(templates_bp,         url_prefix=f'{_V1}/templates')
    app.register_blueprint(doc_requests_bp,    url_prefix=f'{_V1}/document-requests')
    app.register_blueprint(fieldwork_bp,      url_prefix=f'{_V1}/fieldwork')
    app.register_blueprint(learning_bp,        url_prefix=f'{_V1}/learning')
    app.register_blueprint(documentation_bp,   url_prefix=f'{_V1}/documentation')

    from .api.websocket import push_event  # noqa
    from .api.studio import studio_bp
    app.register_blueprint(studio_bp, url_prefix=f'{_V1}/studio')

    from routes.agents import agents_bp
    app.register_blueprint(agents_bp, url_prefix=f'{_V1}/agents')

    from routes.skills import skills_bp
    app.register_blueprint(skills_bp, url_prefix=f'{_V1}/skills')

    # Backward-compatibility redirect: /api/<path> → /api/v1/<path> (308 permanent).
    # Keeps existing satellite-app integrations working during the migration window.
    # Remove this block once all callers have been updated to use /api/v1/.
    @app.route('/api/<path:subpath>', methods=[
        'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS', 'HEAD',
    ])
    def _api_v1_redirect(subpath):
        from flask import redirect, request as _req, abort
        if subpath.startswith('v1/') or subpath == 'v1':
            abort(404)
        new_url = _req.host_url.rstrip('/') + '/api/v1/' + subpath
        qs = _req.query_string.decode()
        if qs:
            new_url += '?' + qs
        return redirect(new_url, code=308)

    # Root endpoint
    @app.route('/.well-known/jwks.json')
    def jwks():
        from .services.jwt_utils import public_jwks
        response = jsonify(public_jwks())
        response.headers['Cache-Control'] = 'public, max-age=300'
        return response

    @app.route('/')
    def index():
        return jsonify({
            'name': 'AURA API',
            'version': '1.0.0',
            'api_base': '/api/v1',
            'description': 'Enterprise Audit Intelligence Platform API',
            'status': 'running',
        })

    # Health check endpoint
    @app.route('/health')
    def health():
        """Minimal unauthenticated liveness endpoint for container health checks."""
        checks = {}
        try:
            # Test database connection
            db.session.execute(text('SELECT 1'))
            checks['database'] = 'healthy'
        except Exception:
            _startup_log.exception('Health check database probe failed')
            checks['database'] = 'unhealthy'

        try:
            from .services.session_store import is_session_store_healthy
            checks['redis'] = 'healthy' if is_session_store_healthy() else 'unhealthy'
        except Exception:
            _startup_log.exception('Health check Redis probe failed')
            checks['redis'] = 'unhealthy'

        try:
            from .extensions import celery
            ping = celery.control.inspect(timeout=1).ping() or {}
            checks['celery'] = 'healthy' if ping else 'unhealthy'
        except Exception:
            _startup_log.exception('Health check Celery probe failed')
            checks['celery'] = 'unhealthy'

        try:
            from .telemetry import get_metrics
            metrics = get_metrics()
            if metrics:
                if 'db_connected' in metrics:
                    metrics['db_connected'].set(1 if checks['database'] == 'healthy' else 0)
                if 'redis_connected' in metrics:
                    metrics['redis_connected'].set(1 if checks['redis'] == 'healthy' else 0)
        except Exception:
            pass

        required = ['database']
        if app.config.get('HEALTH_REQUIRE_REDIS'):
            required.append('redis')
        if app.config.get('HEALTH_REQUIRE_CELERY'):
            required.append('celery')
        status = 'healthy' if all(checks[name] == 'healthy' for name in required) else 'unhealthy'
        http_status = 200 if status == 'healthy' else 503

        return jsonify({'status': status}), http_status

    # Error handlers
    @app.errorhandler(404)
    def not_found(error):
        return jsonify({'error': 'Not found'}), 404

    @app.errorhandler(500)
    def internal_error(error):
        return jsonify({'error': 'Internal server error'}), 500

    # Register CLI commands (must be inside create_app so they are available
    # when Flask is invoked via FLASK_APP=src/app.py — the __main__ block
    # does not run in that context).
    init_db_commands(app)

    # Verify the permission matrix is complete.
    # A missing row in role_permissions silently denies access to the affected
    # endpoint with no indication to the operator that the seed is incomplete.
    # We detect that at startup — loudly — so it is never discovered in prod by
    # a user who suddenly cannot access a feature they should have.
    _check_permissions(app)

    # ── Skills & Agents Studio ────────────────────────────────────────────────
    # Load agents inside the app context so agent_loader can read current_app.config.
    # Failure to load the studio is non-fatal — AURA continues without custom agents.
    from .services.agent_loader import agent_loader as _agent_loader
    try:
        with app.app_context():
            _agent_loader.load_all_agents()
        app.agent_loader = _agent_loader
        _startup_log.info('Skills & Agents Studio initialised.')
    except Exception as exc:
        _startup_log.warning('Skills & Agents Studio failed to initialise: %s', exc)
        app.agent_loader = _agent_loader  # still attach so blueprints don't AttributeError

    # Initialize OpenTelemetry distributed tracing
    if os.getenv('OTEL_ENABLED', 'false').lower() == 'true':
        try:
            from .telemetry import init_tracing
            init_tracing(app=app)
            _startup_log.info('OpenTelemetry tracing enabled')
        except Exception as exc:
            _startup_log.warning('OpenTelemetry init failed — tracing disabled: %s', exc)

    return app


def _check_permissions(app):
    """Validate the role_permissions table against REQUIRED_PERMISSIONS."""
    from .models.role_permission import RolePermission
    try:
        with app.app_context():
            missing = RolePermission.assert_permissions_complete()
    except Exception as exc:
        # DB may not be set up yet (fresh install before flask init-db).
        _startup_log.warning(
            'Permission matrix check skipped — DB not ready: %s. '
            'Run flask init-db then restart.', exc,
        )
        return

    if not missing:
        return

    msg = (
        f'{len(missing)} permission(s) missing from role_permissions table: '
        + ', '.join(f'{r}/{res}/{act}' for r, res, act in missing)
        + ' — run `flask init-db` to seed them.'
    )
    if app.config.get('FLASK_ENV') == 'production':
        raise RuntimeError(
            'FATAL: ' + msg + ' Refusing to start with an incomplete permission matrix.'
        )
    _startup_log.warning('Permission matrix incomplete: %s', msg)


# CLI commands for database management
def init_db_commands(app):
    """Initialize database CLI commands"""

    @app.cli.command('init-db')
    def init_db():
        """Initialize the database"""
        db.create_all()
        print('Database initialized')

    @app.cli.command('seed-db')
    def seed_db():
        """Seed database with initial data"""
        from .models import RolePermission, User, AuditCategory

        # Seed role permissions
        RolePermission.seed_default_permissions()

        # Seed audit categories
        AuditCategory.seed()
        print('Audit categories seeded')

        # Guard: refuse to seed with the dev fallback password in production.
        if os.getenv('FLASK_ENV') == 'production' and not os.getenv('ADMIN_PASSWORD'):
            raise RuntimeError(
                "FATAL: seed-db was run in production but ADMIN_PASSWORD is not set. "
                "Set ADMIN_PASSWORD in the environment before seeding, or the "
                "super admin account would be created with the insecure default password."
            )

        # Create default admin user if not exists
        admin_email = os.getenv('ADMIN_EMAIL', 'admin@example.com')
        admin_username = admin_email.split('@')[0]
        admin = User.query.filter_by(username=admin_username).first()
        if not admin:
            admin = User(
                username=admin_username,
                email=admin_email,
                first_name='Admin',
                last_name='User',
                role=UserRole.SUPER_ADMIN,
                department='IT',
                is_active=True
            )
            admin.set_password(os.getenv('ADMIN_PASSWORD', 'ChangeMe!'))
            db.session.add(admin)
            db.session.commit()
            print(f'Default admin user created: {admin_email}')

        print('Database seeded successfully')

    @app.cli.command('reset-db')
    def reset_db():
        """Drop and recreate database (WARNING: destroys all data)"""
        if input('Are you sure? This will delete all data. (yes/no): ') == 'yes':
            db.drop_all()
            db.create_all()
            print('Database reset complete')
        else:
            print('Operation cancelled')


if __name__ == '__main__':
    app = create_app()
    init_db_commands(app)
    app.run(
        debug=os.environ.get('FLASK_DEBUG', 'false').lower() == 'true',
        host='0.0.0.0',  # nosec B104
        port=5000
    )


# Module-level alias so the Celery worker can start with:
#   celery -A src.app:celery_app worker
