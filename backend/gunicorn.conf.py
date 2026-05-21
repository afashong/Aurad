"""
Gunicorn configuration file for AURA Backend
Production WSGI server configuration
"""
import multiprocessing
import os

# Server Socket
bind = "0.0.0.0:5000"
backlog = 2048

# Worker Processes
# GUNICORN_WORKERS defaults to (cpu_count * 2 + 1) which suits CPU-bound workloads.
# For LLM-backed deployments where workers spend most time waiting on Ollama I/O,
# a lower fixed value (e.g. 4) prevents RAM exhaustion.  Override via env var.
_default_workers = multiprocessing.cpu_count() * 2 + 1
workers = int(os.getenv('GUNICORN_WORKERS', _default_workers))
worker_class = "eventlet"  # required for Flask-SocketIO; matches Dockerfile CMD
worker_connections = 1000
max_requests = 1000
max_requests_jitter = 50
# 120 s covers the longest HTTP responses (LLM streaming); eventlet workers
# yield the event loop during I/O so this threshold is rarely triggered.
timeout = 120
keepalive = 2

# Process Naming
proc_name = "aura-backend"

# Server Mechanics
daemon = False
# pidfile omitted — the non-root aura user (uid 1001) has no write access to
# /var/run/ inside the container. Compose and the orchestrator track the
# process via the container PID rather than a pidfile.
user = None
group = None
tmp_upload_dir = None

# Logging — stdout/stderr so Docker/Kubernetes log drivers pick them up
# automatically. Writing to files inside the container bypasses docker logs,
# kubectl logs, and all log aggregators that tail the container stream.
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# SSL Configuration (if using Gunicorn for SSL, otherwise use Nginx)
# keyfile = "/path/to/ssl/key.pem"
# certfile = "/path/to/ssl/cert.pem"

# Security
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# Development Override (use reload for auto-restart on code changes)
if os.getenv('FLASK_ENV') == 'development':
    reload = True
    loglevel = "debug"
