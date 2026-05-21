"""
Shared outbound HTTP sessions with connection pooling.

Each external service gets a dedicated requests.Session so that TCP
connections to that host are reused across calls within the same gunicorn
worker process.  Without pooling, every requests.get/post opens a new
TCP (+ TLS) connection — on a high-frequency Ollama path this adds ~10-30 ms
of handshake overhead per call.

Usage
─────
    from .http_client import arat_http, ollama_http

    resp = arat_http.post(url, json=payload, timeout=10)
    resp = ollama_http.get(url, timeout=5)

Notes
─────
- Sessions are NOT thread-safe when mutated (e.g. session.headers["foo"] = ...)
  but are safe for concurrent reads via the pool.  Only set headers at import
  time (done below) — never inside a request handler.
- gunicorn forks workers AFTER module import, so each worker gets its own
  copy of these sessions.  The pool is not shared across workers, which is
  the correct behaviour (each worker holds its own connection pool).
- Pool size: pool_connections = number of unique host:port targets per session,
  pool_maxsize = max idle connections kept open per host.
"""
import requests
from requests.adapters import HTTPAdapter


def _make_session(pool_connections: int = 2, pool_maxsize: int = 10) -> requests.Session:
    """Create a Session with an HTTPAdapter sized for the given workload."""
    session = requests.Session()
    adapter = HTTPAdapter(
        pool_connections=pool_connections,
        pool_maxsize=pool_maxsize,
        max_retries=0,          # callers handle retries explicitly
    )
    session.mount('http://', adapter)
    session.mount('https://', adapter)
    return session


# ── Per-service sessions ──────────────────────────────────────────────────────

# ARat: up to 10 concurrent calls (onboarding, audit sync, risk, recommendations)
arat_http: requests.Session = _make_session(pool_maxsize=10)

# PreRat: checklist push, historical exceptions, risk scores
prerat_http: requests.Session = _make_session(pool_maxsize=10)

# Forma (ECAP): report generation, template filling
forma_http: requests.Session = _make_session(pool_maxsize=10)

# ADERM: document requests, status polling, approved docs
aderm_http: requests.Session = _make_session(pool_maxsize=10)

# Ollama: higher concurrency — multiple agent workers may call it in parallel
ollama_http: requests.Session = _make_session(pool_maxsize=20)

# Generic session for low-frequency one-off calls (startup checks, etc.)
default_http: requests.Session = _make_session(pool_maxsize=4)
