# AURA — Code Review Remediation Spec

**Version:** 1.0  
**Date:** 2026-05-07  
**Status:** Draft — awaiting implementation  
**Scope:** Fixes for all Critical, Important, and Suggestion findings from the May 2026 code review.

---

## 1. Objective

Resolve every finding identified in the code review across four categories — security hardening, correctness bugs, performance, and architecture / readability — while preserving all existing behaviour. No new end-user features are introduced. Each fix must be accompanied by at least one unit or integration test that proves the corrected behaviour and would have caught the original bug.

**Target users of this spec:** Backend and frontend engineers working in the AURA monorepo.

---

## 2. Findings Inventory & Acceptance Criteria

Each finding is labelled with the ID used in the review report.

---

### 2.1 Security Hardening

---

#### S1 — SSO tokens must not appear in URL query strings

**Files:** `backend/src/api/integrations.py` lines 127, 183, 512, 696

**Problem:** Four SSO endpoints construct `target_url` by appending the full JWT as a `?token=` query parameter. Tokens appear in Nginx access logs, browser history, and HTTP `Referer` headers.

**Fix — Short-lived code exchange:**

1. Add a Redis key namespace `sso_code:{code}` with a 30-second TTL.
2. In each SSO endpoint, generate a 32-byte cryptographic random code (`secrets.token_urlsafe(32)`), store `{code: sso_token}` in Redis, and return `targetUrl` with `?code=<code>` instead of `?token=<sso_token>`.
3. Add a new endpoint `POST /api/v1/integrations/exchange-code` (no user JWT required — called server-to-server by the receiving app):
   - Requires `X-Integration-Secret` header (same guard as `/verify-sso`).
   - Accepts `{ "code": "..." }`, looks up `sso_code:{code}` in Redis, deletes the key, returns `{ "token": "<sso_jwt>" }`.
   - Returns 404 if the code is missing or expired.
4. Remove all `sso_token` values from the `targetUrl` strings in the four existing endpoints.
5. The `ssoToken` field in the JSON response body may remain for backward compatibility — it is only readable by the AURA frontend over HTTPS and does not appear in logs.

**Acceptance criteria:**
- `targetUrl` in all four SSO endpoint responses contains `?code=` not `?token=`.
- `POST /exchange-code` with a valid code returns the SSO token and deletes the Redis key (single-use).
- A second call with the same code returns 404.
- A call without `X-Integration-Secret` returns 401.
- An expired code (> 30 s) returns 404.

---

#### S2 — Missing admin authorization on three admin endpoints

**File:** `backend/src/api/integrations.py` lines 1643, 1730, 1758

**Problem:** `aderm_reconciliation_manual_retry`, `aderm_dead_letter_reprocess`, and `aderm_dead_letter_discard` use `@require_auth` only. Any role can trigger these.

**Fix:** Replace `@require_auth` with `@require_role([UserRole.SUPER_ADMIN])` on all three endpoints.

**Acceptance criteria:**
- An `AUDITOR`-role token receives 403 from all three endpoints.
- An `AUDIT_HEAD`-role token receives 403 from all three endpoints.
- A `SUPER_ADMIN`-role token succeeds (200/409 depending on state).

---

#### S3 — TOTP failures have no brute-force protection

**File:** `backend/src/api/auth.py` lines 123–153

**Problem:** The login flow resets `failed_login_attempts` after a correct password but before TOTP verification. Failed TOTP codes do not increment any counter, allowing unlimited TOTP guessing by an attacker who knows the password.

**Fix:**

1. Move the lockout-counter reset to occur only after both password AND TOTP pass (i.e., after line 153, just before the "Log successful login" block).
2. Add a Redis-backed TOTP failure counter keyed on `totp_fail:{user_id}` with a 10-minute TTL.
3. After a failed TOTP or backup-code check, increment the counter and return 429 with a `Retry-After` header when the count exceeds 5.
4. On successful TOTP verification, delete the key.

The TOTP failure counter is separate from the password lockout so that a locked-out TOTP account does not lock out the password path and vice-versa.

**Acceptance criteria:**
- 6 consecutive failed TOTP codes (correct password, wrong TOTP) receive 429 on the 6th attempt.
- A successful TOTP code after fewer than 6 failures resets the counter and logs in normally.
- A correct password without a TOTP code still returns `{ "requires_2fa": true }` (no counter increment — this is not a failure attempt).
- The lockout-counter reset only occurs after full authentication (password + TOTP).

---

#### S4 — Token fragment must not be logged

**File:** `backend/src/middleware/auth.py` lines 81, 86, 93

**Problem:** Three `logger.debug(...)` calls log the first 30 characters of the JWT, the mock-auth flag, auth service class name, and full payload. Token fragments and internal auth state should not appear in logs at any level.

**Fix:** Remove lines 81–93 entirely. The `_authenticate_request` function is self-documenting; the debug scaffolding served its purpose during development.

**Acceptance criteria:**
- No test required; verify by grep: `grep -r "token\[:30\]" backend/` must return zero results.
- `grep -r "Auth service:" backend/` must return zero results.

---

#### S5 — Raw exception strings must not reach clients

**Files:** `backend/src/api/auth.py` lines 217, 402, 527; `backend/src/api/evidence.py` lines 190, 240, 273, 308, 333; and throughout other API files.

**Problem:** `return jsonify({'error': str(e)})` exposes LDAP bind strings, SQLAlchemy column names, and internal service URLs to HTTP clients.

**Fix:**

1. Create a helper in `backend/src/api/_helpers.py`:
   ```python
   import logging
   _log = logging.getLogger(__name__)

   def internal_error(e: Exception, public_msg: str, status: int = 500):
       _log.exception(public_msg)
       return {'error': public_msg}, status
   ```
2. Replace every `return jsonify({'error': f'Failed to ...: {str(e)}'}), 5xx` pattern with `return jsonify(internal_error(e, 'Failed to ...')[0]), 500`.
3. For `auth.py:217` (AD authentication failure), replace `return jsonify({'error': str(e)}), 401` with `return jsonify({'error': 'Invalid username or password'}), 401` — the LDAP error is already logged by the auth service.

**Acceptance criteria:**
- Integration test: trigger a DB error during evidence creation (mock `db.session.commit` to raise); assert the response body does not contain Python exception class names or SQL keywords.
- Unit test: call the auth `ValueError` path with a message containing a DC string; assert response body `error` equals `'Invalid username or password'`.

---

### 2.2 Correctness Bugs

---

#### C1 — Dead-letter discard endpoint is a no-op

**File:** `backend/src/api/integrations.py` lines 1758–1780

**Problem:** The DELETE `/dead-letter/<id>` endpoint logs, then returns `{"discarded": True}` without deleting or soft-deleting the record.

**Fix:** After `log_api_access(...)`, add:
```python
db.session.delete(wl)
db.session.commit()
```

If a soft-delete pattern is preferred (to preserve the audit trail), add a `discarded_at` column to `WebhookDeliveryLog` and set it instead of hard-deleting. Document the choice in a comment above the delete line.

**Decision required before implementation:** hard-delete or soft-delete? Default to hard-delete unless the audit trail requirement dictates otherwise.

**Acceptance criteria:**
- After DELETE, `db.session.get(WebhookDeliveryLog, log_id)` returns `None` (hard-delete path).
- The endpoint returns 200 with `{"discarded": true, "logId": "..."}`.
- Calling DELETE again on the same ID returns 404.

---

#### C2 — Undefined `logger` crashes prescoping error path

**File:** `backend/src/api/integrations.py` line 296

**Problem:** `prescoping_analyze` uses `logger.error(...)` in its except block, but the module-level logger is named `_log`. This raises `NameError` on any exception, turning a degraded-service path into an unhandled crash.

**Fix:** Replace `logger.error(...)` on line 296 with `_log.error(...)`.

**Acceptance criteria:**
- Unit test: mock `AgentOrchestrator.run` to raise `RuntimeError("test")`; assert the endpoint returns HTTP 500 with `{"success": false}` and does not raise `NameError`.

---

#### C3 — prescoping_analyze returns HTTP 200 on error

**File:** `backend/src/api/integrations.py` lines 296–301

**Problem:** The except block returns `jsonify(...)` without a status code, so Flask defaults to 200 even when `success: false`.

**Fix:** Add `, 500` to the return statement:
```python
return jsonify({'success': False, 'error': 'Pre-scoping analysis failed'}), 500
```
Per S5, do not include `str(e)` in the response body.

**Acceptance criteria:**
- Same test as C2: assert response status code is 500.

---

#### C4 — Non-integer query params cause unhandled 500

**Files:** `backend/src/api/evidence.py` lines 67–68; `backend/src/api/integrations.py` line 1576; `backend/src/api/auth.py` line 549.

**Problem:** `int(request.args.get('page', 1))` raises `ValueError` on a non-numeric string, returning an unhandled 500.

**Fix:** Add a shared safe-int helper in `backend/src/api/_helpers.py`:
```python
def safe_int(value, default: int, min_val: int = 1, max_val: int = None) -> int:
    try:
        result = int(value)
    except (TypeError, ValueError):
        return default
    if min_val is not None:
        result = max(min_val, result)
    if max_val is not None:
        result = min(max_val, result)
    return result
```
Replace all bare `int(request.args.get(...))` calls in the three files with `safe_int(request.args.get(...), default=1)`.

**Acceptance criteria:**
- Integration test: `GET /api/v1/evidence?page=abc` returns 200 with page 1 results (not 500).
- `GET /api/v1/evidence?limit=abc` returns 200 with the default limit.

---

### 2.3 Performance

---

#### P1 — N+1 / large IN clause for department scoping in activity log

**File:** `backend/src/api/auth.py` lines 562–565

**Problem:** All users in a department are loaded into Python before building an `IN` clause.

**Fix:** Replace with a correlated subquery:
```python
from sqlalchemy import select as _select
dept_subq = _select(User.id).where(User.department == user.department).scalar_subquery()
query = query.filter(AuditAccessLog.user_id.in_(dept_subq))
```

**Acceptance criteria:**
- Integration test: seed 50 users in one department; assert `GET /api/v1/auth/activity` issues ≤ 2 SQL queries (1 for subquery + activity, 1 for eager-load join). Use `SQLALCHEMY_ECHO` or `sqlalchemy.event.listen` to count queries.

---

#### P2 — 6 sequential queries in evidence summary

**File:** `backend/src/api/evidence.py` lines 486–533

**Problem:** `evidence_summary` issues 6 separate queries: by_status, by_type, by_source, avg_confidence, auto_approve_eligible, flagged.

**Fix:** Collapse into 3 queries:

1. **Single aggregation query** using `func.count(case(...))` or multiple `GROUP BY` + `UNION ALL` for status/type/source in one round-trip.
2. A second query for `func.avg(confidence_score)`.
3. A third for `auto_approve_eligible` and `flagged` combined:
   ```python
   from sqlalchemy import case as _case
   row = db.session.query(
       func.count(_case((Evidence.confidence_score >= THRESHOLD_AUTO_APPROVE, 1))).label('auto'),
       func.count(_case((Evidence.status == 'flagged', 1))).label('flagged'),
       func.avg(Evidence.confidence_score).label('avg_conf'),
   ).filter(
       Evidence.audit_id == audit_id,
       Evidence.deleted_at.is_(None),
   ).one()
   ```
   Merge the status/type/source aggregations into one query using `GROUP BY` on a combined `(status, evidence_type, source)` or three parallel subqueries in one `UNION`.

**Acceptance criteria:**
- Integration test: `GET /api/v1/evidence/summary/<audit_id>` with 100 evidence records issues ≤ 3 SQL queries.

---

#### P3 — Synchronous HTTP in gunicorn worker

**File:** `backend/src/api/integrations.py` lines 619–636 (`arat_push_insights`)

**Problem:** `requests.post(...)` with a 15-second timeout blocks the gunicorn worker thread. Under ARat unavailability, all workers can be blocked simultaneously.

**Fix:**

1. Create `backend/src/tasks/arat_tasks.py`:
   ```python
   from ..celery_app import celery
   
   @celery.task(bind=True, max_retries=3, default_retry_delay=60)
   def push_arat_insights(self, payload: dict, arat_url: str):
       import requests
       try:
           response = requests.post(f"{arat_url}/api/insights", json=payload, timeout=15)
           response.raise_for_status()
       except Exception as exc:
           raise self.retry(exc=exc)
   ```
2. In `arat_push_insights` endpoint, replace the `requests.post` block with:
   ```python
   push_arat_insights.delay(insights_payload, arat_url)
   return jsonify({'success': True, 'message': 'Insights queued for delivery'}), 202
   ```

**Acceptance criteria:**
- Unit test: mock `push_arat_insights.delay`; assert the endpoint returns 202 without making any outbound HTTP call.
- The Celery task retries up to 3 times on network errors.

---

#### P4 — httpx.AsyncClient resource leak in LLMService

**File:** `backend/src/ai/llm_service.py` lines 41, 378

**Problem:** `httpx.AsyncClient` is created in `__init__` with no guarantee that `close()` is called on shutdown.

**Fix:** Implement async context manager support:
```python
async def __aenter__(self):
    return self

async def __aexit__(self, *args):
    await self.client.aclose()
```
All call sites that construct `LLMService()` directly must use `async with LLMService() as svc:` or be refactored to a module-level singleton with explicit shutdown in the app lifespan.

**Acceptance criteria:**
- Unit test: construct and `await` `LLMService.__aexit__`; assert `client.is_closed` is True.

---

### 2.4 Architecture & Readability

---

#### A1 — Imports scattered through app.py

**File:** `backend/src/app.py` lines 24–25, 106–107

**Problem:** `from sqlalchemy import text`, `from flask_cors import CORS`, and several other stdlib/third-party imports appear after function definitions, violating PEP 8 and making the dependency graph harder to read.

**Fix:** Move all imports to the top of the file, ordered: stdlib → third-party → local. The two helper functions defined before the imports (`_normalize_path`, `_CorrelationIdFilter`) must be relocated below the import block.

**Acceptance criteria:**
- `flake8 --select=E402 backend/src/app.py` returns zero violations.

---

#### A2 — Non-package imports for `routes` blueprints

**File:** `backend/src/app.py` lines 341–345

**Problem:**
```python
from routes.agents import agents_bp
from routes.skills import skills_bp
```
These are bare module imports that only resolve when `backend/` is on `PYTHONPATH`. All other blueprints use relative imports.

**Fix:** Move `backend/routes/agents.py` and `backend/routes/skills.py` into `backend/src/routes/` and update the imports to relative:
```python
from .routes.agents import agents_bp
from .routes.skills import skills_bp
```
Update any `__init__.py` as needed.

**Acceptance criteria:**
- `python -c "from backend.src.app import create_app"` succeeds from the project root with `PYTHONPATH=backend`.
- The agent and skill blueprints are reachable at their existing URL prefixes.

---

#### A3 — TOTP verification logic duplicated across three endpoints

**File:** `backend/src/api/auth.py` lines 141, 691, 750

**Problem:** `pyotp.TOTP(user.get_totp_secret()).verify(code, valid_window=1)` appears in three separate places. The backup-code fallback exists only in the login path.

**Fix:** Extract to a single helper `_verify_totp_code(user, code: str) -> bool` in `auth.py`:
```python
def _verify_totp_code(user: User, code: str) -> bool:
    """Verify a TOTP code or a backup code. Burns backup codes on use."""
    totp = pyotp.TOTP(user.get_totp_secret())
    if totp.verify(code.strip(), valid_window=1):
        return True
    return _use_backup_code(user, code)
```
Replace all three inline verify blocks with `_verify_totp_code(user, code)`.

**Acceptance criteria:**
- Unit test: `_verify_totp_code` with a valid TOTP code returns True.
- Unit test: `_verify_totp_code` with a valid backup code returns True and burns the code.
- Unit test: `_verify_totp_code` with an invalid code and no backup codes returns False.

---

#### A4 — LLMService reads model names at class-definition time

**File:** `backend/src/ai/llm_service.py` lines 20–23

**Problem:** `MODELS` is a class-level dict populated from `os.getenv(...)` at import time. Config values set after import (e.g., in tests or dynamic overrides) are not reflected.

**Fix:** Move model resolution into `select_model()` using `current_app.config` when inside a Flask context, falling back to `os.getenv` when not:
```python
def _model_for_tier(self, tier: str) -> str:
    tier_map = {'fast': 'AGENT_MODEL_FAST', 'balanced': 'AGENT_MODEL_ANALYST', 'powerful': 'AGENT_MODEL_BRAIN'}
    env_key = tier_map.get(tier, 'AGENT_MODEL_ANALYST')
    try:
        from flask import current_app
        return current_app.config.get(env_key, os.getenv(env_key, self.default_model))
    except RuntimeError:
        return os.getenv(env_key, self.default_model)
```

**Acceptance criteria:**
- Unit test: set `app.config['AGENT_MODEL_FAST'] = 'custom-model'` in a Flask test context; assert `select_model('chat')` returns `'custom-model'`.

---

#### S6 — Enforce HTTPS across all config defaults, env examples, and SSO URL validation

**Files:** `backend/src/config/config.py`, `backend/.env.example`, `backend/src/api/integrations.py`

**Problem:** Multiple config defaults and the `.env.example` use `http://` for CORS origins, frontend URL, and external service base URLs. The SSO endpoint also constructs `targetUrl` without validating that the base URL uses HTTPS. TLS termination is handled by Nginx, but the defaults should be safe by design.

**Fix — four changes:**

1. **config.py defaults:** Change `CORS_ORIGINS` default to `https://10.4.138.29`, `FRONTEND_URL` default to `https://10.4.138.29`, and `SMTP_USE_TLS` default to `true`.
2. **.env.example:** Update `CORS_ORIGINS`, `FRONTEND_URL`, `SMTP_USE_TLS` and the `ADERM_URL` / `PRERAT_URL` / `ARAT_URL` / `FORMA_URL` examples to `https://`.
3. **integrations.py SSO URL validation:** Before constructing `targetUrl` in each of the four SSO endpoints, validate that the base URL starts with `https://` in production; log a warning (not an error) in development so the dev stack remains functional with plain HTTP.
4. **nginx.conf:** Add HTTP→HTTPS redirect on port 80 and ensure the server block listens on port 443. The application process (Flask/Gunicorn) continues to speak plain HTTP internally — Nginx handles TLS termination.

**Infrastructure note:** The Flask app itself does not need TLS certificates — Nginx terminates TLS and proxies plain HTTP to the app. This is the existing architecture; the change is to document it correctly in `nginx.conf` and enforce HTTPS-only external-facing URLs by default.

**Acceptance criteria:**
- `Config.CORS_ORIGINS` default value starts with `https://`.
- `Config.FRONTEND_URL` default value starts with `https://`.
- `Config.SMTP_USE_TLS` default is `True`.
- All four external service URL examples in `.env.example` use `https://`.
- In production (`FLASK_ENV=production`), an SSO endpoint called with an `http://` base URL returns a warning in logs but still functions (TLS enforcement is at the Nginx layer).
- `nginx.conf` contains an HTTP→HTTPS redirect on port 80.

---

## 3. Project Structure After Remediation

No new top-level directories are added. Changes:

```
backend/
  src/
    api/
      _helpers.py          ← NEW: safe_int, internal_error helpers
      integrations.py      ← exchange-code endpoint, admin role guards, async insights
      auth.py              ← TOTP helper, lockout fix, counter reset fix, import cleanup
      evidence.py          ← safe_int, collapsed summary queries
    middleware/
      auth.py              ← remove debug token logging
    routes/                ← NEW: moved from backend/routes/
      agents.py
      skills.py
      __init__.py
    ai/
      llm_service.py       ← async context manager, dynamic config lookup
    tasks/
      arat_tasks.py        ← NEW: push_arat_insights Celery task
    app.py                 ← import ordering fix, updated routes import
  tests/                   ← NEW: test package (no tests currently exist)
    conftest.py            ← app factory, DB fixtures, Redis mock
    test_auth.py           ← TOTP lockout, lockout-reset ordering
    test_integrations.py   ← SSO code exchange, admin auth, dead-letter discard
    test_evidence.py       ← safe_int, summary query count
    test_llm_service.py    ← async client lifecycle
    test_arat_tasks.py     ← Celery task retry
```

---

## 4. Code Style

- **Python:** Follow existing conventions (PEP 8, ruff config at `backend/ruff.toml`). No new type annotations required but do not remove existing ones. Max line length: 100.
- **Imports:** stdlib → third-party → local, separated by blank lines. Relative imports for everything inside `src/`.
- **Comments:** One-line WHY comments only. Do not document WHAT the code does.
- **Error responses:** Always use `internal_error(e, "short public message")` helper for 5xx paths. Never include `str(e)` in the response body.
- **Tests:** Use `pytest`. Fixtures in `conftest.py`. Integration tests use the `TestingConfig` (SQLite in-memory or Postgres via `DATABASE_URL`). Mock Redis with `fakeredis`.

---

## 5. Testing Strategy

### Test framework
- `pytest` with `pytest-flask` for request context.
- `fakeredis` for Redis (session store, TOTP counter, SSO code exchange).
- `unittest.mock.patch` for external HTTP calls (ARat, ADERM).
- `sqlalchemy.event.listen('after_cursor_execute', ...)` for query-count assertions in performance tests.

### Coverage requirements
Each finding must have at least:
- **One unit test** verifying the corrected behaviour in isolation.
- **One integration test** (Flask test client + real SQLite/Postgres) demonstrating the end-to-end path.

### Test naming convention
```
test_<finding_id>_<description>.py::test_<scenario>
# e.g.
test_s3_totp_lockout.py::test_sixth_failed_totp_returns_429
test_c1_dead_letter_discard.py::test_discard_removes_record
```

---

## 6. Boundaries

### Always do
- Run `ruff check backend/src` and `ruff format backend/src` before marking a fix complete.
- Add a `# Fixes: <finding-id>` comment on the first changed line of each fix so git blame links back to this spec.
- Keep all existing API response shapes. Fixes must not change field names or remove fields that the frontend consumes.
- Commit each finding's fix as a separate commit with the finding ID in the message: `fix(S1): replace SSO token-in-URL with code exchange`.

### Ask before doing
- Any change to the `WebhookDeliveryLog` schema (adding `discarded_at` column) — requires a new Alembic migration and ops sign-off before deploying.
- Adding the `sso_code:*` Redis namespace — confirm with ops that the Redis instance has sufficient memory budget.
- Changing `aderm_dead_letter_discard` to hard-delete — confirm the audit trail requirement with the compliance team first.

### Never do
- Change the public URL prefixes of any existing endpoint (backward-compat is mandatory).
- Disable any existing rate limiter.
- Remove the `ssoToken` field from SSO endpoint response bodies (frontend reads it).
- Introduce new third-party dependencies without updating `requirements.txt` and `requirements-ci.txt`.
- Touch the Alembic migration history files except to add new migration files at the end.
