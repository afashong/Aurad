"""
Redis-backed circuit breaker for the Ollama LLM service.

Why
───
Ollama can go temporarily unavailable for legitimate reasons — a model is
being loaded, the GPU ran OOM, or the container was restarted.  Without a
circuit breaker every queued LLM task will block for its full connect/read
timeout before failing, filling the heavy Celery queue with retrying tasks
and hammering Redis with retry bookkeeping.  A circuit breaker detects the
outage quickly and fast-fails subsequent tasks until Ollama recovers.

States
──────
  CLOSED    — normal operation.  All requests pass through.
  OPEN      — failure threshold exceeded.  Requests are fast-failed without
               attempting to contact Ollama.  Opens for COOLDOWN seconds.
  HALF_OPEN — cooldown elapsed.  One probe request is allowed; if it succeeds
               the circuit closes; if it fails the circuit reopens.

Configuration (all via Flask config / env vars)
───────────────────────────────────────────────
  OLLAMA_CB_FAILURE_THRESHOLD  int  failures in window before OPEN  (default 5)
  OLLAMA_CB_FAILURE_WINDOW     int  counting window in seconds       (default 60)
  OLLAMA_CB_COOLDOWN           int  OPEN → HALF_OPEN after N secs    (default 120)

Usage
─────
    from .circuit_breaker import OllamaCircuitBreaker

    cb = OllamaCircuitBreaker.from_app(current_app)
    if not cb.allow_request():
        raise OllamaUnavailableError('Circuit breaker is OPEN — Ollama unavailable')
    try:
        result = call_ollama(...)
        cb.record_success()
    except OllamaError:
        cb.record_failure()
        raise
"""
import time
import logging
from enum import Enum

import redis as _redis_mod

logger = logging.getLogger(__name__)


class CBState(str, Enum):
    CLOSED    = 'closed'
    OPEN      = 'open'
    HALF_OPEN = 'half_open'


class OllamaUnavailableError(RuntimeError):
    """Raised when the circuit breaker is OPEN and a request is fast-failed."""


class OllamaCircuitBreaker:
    """
    Redis-backed circuit breaker for an external service.

    service_name controls the Redis key namespace so the same class can be
    used for multiple services simultaneously (Ollama, ARat, etc.) without
    their failure counters or state bleeding into each other.
    """

    def __init__(
        self,
        redis_url: str,
        failure_threshold: int = 5,
        failure_window: int = 60,
        cooldown: int = 120,
        service_name: str = 'ollama',
    ):
        self._r = _redis_mod.Redis.from_url(redis_url, decode_responses=True)
        self.failure_threshold = failure_threshold
        self.failure_window = failure_window
        self.cooldown = cooldown
        self._svc = service_name
        # Redis key names are namespaced by service so multiple CBs coexist
        self._KEY_STATE     = f'{service_name}:cb:state'
        self._KEY_FAILURES  = f'{service_name}:cb:failures'
        self._KEY_OPENED_AT = f'{service_name}:cb:opened_at'
        self._KEY_PROBE     = f'{service_name}:cb:probe'

    # ── Factory ───────────────────────────────────────────────────────────────

    @classmethod
    def from_app(cls, app, service_name: str = 'ollama') -> 'OllamaCircuitBreaker':
        """
        Construct from a Flask app's config.

        For Ollama (default):
            OllamaCircuitBreaker.from_app(app)

        For ARat:
            OllamaCircuitBreaker.from_app(app, service_name='arat')
        """
        prefix = service_name.upper().replace('-', '_')
        return cls(
            redis_url=app.config['CACHE_REDIS_URL'],
            failure_threshold=int(app.config.get(f'{prefix}_CB_FAILURE_THRESHOLD',
                                                  app.config.get('OLLAMA_CB_FAILURE_THRESHOLD', 5))),
            failure_window=int(app.config.get(f'{prefix}_CB_FAILURE_WINDOW',
                                              app.config.get('OLLAMA_CB_FAILURE_WINDOW', 60))),
            cooldown=int(app.config.get(f'{prefix}_CB_COOLDOWN',
                                        app.config.get('OLLAMA_CB_COOLDOWN', 120))),
            service_name=service_name,
        )

    # ── State machine ─────────────────────────────────────────────────────────

    def state(self) -> CBState:
        """Return the current circuit state, applying OPEN → HALF_OPEN transition."""
        raw = self._r.get(self._KEY_STATE) or CBState.CLOSED
        if raw == CBState.OPEN:
            opened_at = self._r.get(self._KEY_OPENED_AT)
            if opened_at and (time.time() - float(opened_at)) >= self.cooldown:
                # Cooldown elapsed — move to HALF_OPEN so one probe can test Ollama
                self._r.set(self._KEY_STATE, CBState.HALF_OPEN)
                logger.info('%s circuit breaker → HALF_OPEN (cooldown elapsed)', self._svc)
                return CBState.HALF_OPEN
        try:
            return CBState(raw)
        except ValueError:
            return CBState.CLOSED

    def allow_request(self) -> bool:
        """
        Return True if the request should be forwarded to Ollama.

        CLOSED  → always True
        HALF_OPEN → True only for the first caller (probe); subsequent callers
                    are blocked until the probe resolves to avoid thundering herd
        OPEN    → always False
        """
        st = self.state()
        if st == CBState.CLOSED:
            return True
        if st == CBState.HALF_OPEN:
            # Use SET NX (set if not exists) as a distributed mutex — only the
            # first worker to call allow_request() gets the probe slot.
            acquired = self._r.set(self._KEY_PROBE, '1', nx=True, ex=self.cooldown)
            if acquired:
                logger.info('%s circuit breaker: probe request allowed (HALF_OPEN)', self._svc)
                return True
            logger.warning('%s circuit breaker: HALF_OPEN probe already in flight — fast-failing', self._svc)
            return False
        # OPEN
        return False

    def record_success(self) -> None:
        """Call after a successful Ollama response. Closes the circuit."""
        pipe = self._r.pipeline()
        pipe.set(self._KEY_STATE, CBState.CLOSED)
        pipe.delete(self._KEY_FAILURES, self._KEY_OPENED_AT, self._KEY_PROBE)
        pipe.execute()
        logger.info('%s circuit breaker → CLOSED (success recorded)', self._svc)

    def record_failure(self) -> None:
        """
        Call after an Ollama error (connection refused, timeout, OOM).
        Increments the sliding failure counter; opens the circuit when
        the threshold is exceeded within the counting window.
        """
        pipe = self._r.pipeline()
        pipe.incr(self._KEY_FAILURES)
        pipe.expire(self._KEY_FAILURES, self.failure_window)
        results = pipe.execute()
        failure_count = results[0]

        logger.warning(
            '%s circuit breaker: failure recorded (%d/%d in %ds window)',
            self._svc, failure_count, self.failure_threshold, self.failure_window,
        )

        if failure_count >= self.failure_threshold:
            self._r.set(self._KEY_STATE, CBState.OPEN)
            self._r.set(self._KEY_OPENED_AT, str(time.time()))
            self._r.delete(self._KEY_PROBE)
            logger.error(
                '%s circuit breaker → OPEN (%d failures in %ds). '
                'Cooldown: %ds. Requests will fast-fail until the service recovers.',
                self._svc, failure_count, self.failure_window, self.cooldown,
            )

    # ── Observability ─────────────────────────────────────────────────────────

    def status_dict(self) -> dict:
        """Return a dict suitable for inclusion in the health endpoint."""
        st = self.state()
        opened_at = self._r.get(self._KEY_OPENED_AT)
        failure_count = int(self._r.get(self._KEY_FAILURES) or 0)
        result: dict = {
            'state': st.value,
            'failure_count': failure_count,
            'failure_threshold': self.failure_threshold,
        }
        if opened_at:
            elapsed = time.time() - float(opened_at)
            result['opened_seconds_ago'] = int(elapsed)
            if st == CBState.OPEN:
                result['reopen_in_seconds'] = max(0, int(self.cooldown - elapsed))
        return result
