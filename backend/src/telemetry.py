"""
OpenTelemetry tracing initialization.

Configures distributed tracing for Flask and Celery with Jaeger export.
Supports both Jaeger and OTLP exporters (configurable via env).
"""
import os
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.celery import CeleryInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor

# Prometheus metrics for alerting (imported lazily)
_metrics = None


def _get_otlp_exporter():
    """Configure OTLP exporter for OTel-compatible collectors (Jaeger, Grafana Tempo, etc.)."""
    return OTLPSpanExporter(
        endpoint=os.getenv('OTLP_ENDPOINT', 'http://localhost:4318/v1/traces'),
        headers=os.getenv('OTLP_HEADERS', ''),
    )


def init_tracing(app=None, celery=None):
    """
    Initialize OpenTelemetry tracing for Flask and/or Celery.

    No-op unless OTEL_ENABLED=true. When disabled, returns the default
    no-op tracer so call sites don't need to guard against None.

    Environment variables:
        - OTEL_ENABLED: 'true' to enable (default: false)
        - OTLP_ENDPOINT: OTel collector endpoint
        - OTEL_SERVICE_NAME: defaults to 'aura-backend'
    """
    if os.getenv('OTEL_ENABLED', 'false').lower() != 'true':
        return trace.get_tracer(__name__)

    service_name = os.getenv('OTEL_SERVICE_NAME', 'aura-backend')

    resource = Resource.create({
        SERVICE_NAME: service_name,
        SERVICE_VERSION: os.getenv('APP_VERSION', '1.0.0'),
    })

    provider = TracerProvider(resource=resource)

    exporter = _get_otlp_exporter()

    processor = BatchSpanProcessor(exporter)
    provider.add_span_processor(processor)

    trace.set_tracer_provider(provider)

    if app:
        FlaskInstrumentor().instrument_app(app)
        SQLAlchemyInstrumentor().instrument()
        RequestsInstrumentor().instrument()

    if celery:
        CeleryInstrumentor().instrument()

    return trace.get_tracer(__name__)


def get_tracer(name: str = None):
    """Get a tracer instance for manual instrumentation."""
    return trace.get_tracer(name or __name__)


def get_metrics():
    """
    Get or create metrics registry for Prometheus alerting.
    
    Returns dict with counters/gauges for:
      - aura_http_requests_total (counter with labels: method, endpoint, status)
      - aura_request_duration_seconds (histogram)
      - aura_database_connected (gauge)
      - aura_redis_connected (gauge)
      - aura_ollama_circuit_breaker_state (gauge: 0=closed, 1=half-open, 2=open)
      - aura_celery_queue_length (gauge with label: queue)
      - aura_login_attempts_total (counter)
      - aura_login_failures_total (counter)
    """
    global _metrics
    if _metrics is not None:
        return _metrics
    
    try:
        from prometheus_client import Counter, Histogram, Gauge
        
        _metrics = {
            'http_requests': Counter(
                'aura_http_requests_total',
                'Total HTTP requests',
                ['method', 'endpoint', 'status']
            ),
            'request_duration': Histogram(
                'aura_request_duration_seconds',
                'Request latency in seconds',
                ['method', 'endpoint']
            ),
            'db_connected': Gauge(
                'aura_database_connected',
                'Database connection status (1=up, 0=down)'
            ),
            'redis_connected': Gauge(
                'aura_redis_connected',
                'Redis connection status (1=up, 0=down)'
            ),
            'ollama_circuit_breaker': Gauge(
                'aura_ollama_circuit_breaker_state',
                'Circuit breaker state (0=closed, 1=half-open, 2=open)'
            ),
            'celery_queue_length': Gauge(
                'aura_celery_queue_length',
                'Number of pending tasks in Celery queue',
                ['queue']
            ),
            'celery_task_started': Counter(
                'aura_celery_task_started_total',
                'Total Celery tasks started',
                ['task']
            ),
            'celery_task_succeeded': Counter(
                'aura_celery_task_succeeded_total',
                'Total Celery tasks completed successfully',
                ['task']
            ),
            'celery_task_failed': Counter(
                'aura_celery_task_failed_total',
                'Total Celery tasks failed',
                ['task']
            ),
            'celery_task_duration': Histogram(
                'aura_celery_task_duration_seconds',
                'Celery task runtime in seconds',
                ['task']
            ),
            'login_attempts': Counter(
                'aura_login_attempts_total',
                'Total login attempts',
                ['method']  # 'password' or 'saml'
            ),
            'login_failures': Counter(
                'aura_login_failures_total',
                'Total login failures',
                ['reason']  # 'invalid_password', 'user_not_found', 'inactive', etc.
            ),
        }
    except ImportError:
        _metrics = {}
    
    return _metrics


def record_metric(name: str, value: float = 1, **labels):
    """Record a custom metric."""
    metrics = get_metrics()
    if name in metrics:
        metrics[name].labels(**labels).inc(value)
