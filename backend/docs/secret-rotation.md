# AURA Secret Rotation Runbook

**Classification:** Internal — DevSecOps / Platform Engineering  
**Last reviewed:** 2026-04-04  
**Owner:** Platform Security Team

This document covers zero-downtime rotation procedures for every long-lived secret
in the AURA backend. Follow these procedures in full; partial rotations leave a
window where old and new credentials co-exist without proper verification.

---

## Table of Contents

1. [JWT Secret Key rotation (`JWT_SECRET_KEY`)](#1-jwt-secret-key-rotation)
2. [TOTP Encryption Key rotation (`TOTP_ENCRYPTION_KEY`)](#2-totp-encryption-key-rotation)
3. [Webhook Secret rotation (`*_WEBHOOK_SECRET`)](#3-webhook-secret-rotation)
4. [Database Password rotation](#4-database-password-rotation)
5. [Redis / Broker password rotation](#5-redis--broker-password-rotation)
6. [General checklist for any secret rotation](#6-general-checklist)

---

## 1. JWT Secret Key rotation

**Environment variable:** `JWT_SECRET_KEY`  
**Impact:** All existing access tokens and refresh tokens are invalidated immediately
if you swap to a new key. Users will be logged out.

### Strategy: `kid`-based dual-key rotation (zero forced logout)

AURA's JWT implementation supports a `kid` (key ID) header in each token, allowing
the verifier to look up the right key from a map. This enables a rolling rotation
with no forced logout.

> **Note:** The `kid` versioning feature is implemented in Pair 9 of the remediation
> plan. If you are rotating before that feature is deployed, use the
> hard-cutover procedure in §1.2 instead.

### 1.1 Rolling rotation (requires `kid` versioning, Pair 9+)

**Step 1 — Generate the new key**

```bash
python -c "import secrets; print(secrets.token_hex(64))"
# e.g. output: b3f1a2...  → this is KEY_V2
```

**Step 2 — Add the new key to the key map without removing the old one**

In your secrets manager (Vault, AWS Secrets Manager, etc.) or `.env`:

```bash
# Before rotation:
JWT_SECRET_KEY={"v1": "<OLD_KEY>"}

# After adding new key:
JWT_SECRET_KEY={"v2": "<NEW_KEY>", "v1": "<OLD_KEY>"}
JWT_CURRENT_KID=v2
```

**Step 3 — Rolling restart the Flask workers**

```bash
# Kubernetes:
kubectl rollout restart deployment/aura-backend

# Docker Compose:
docker compose up -d --no-deps --build backend

# Bare metal / Gunicorn:
kill -HUP $(cat gunicorn.pid)   # graceful reload, no downtime
```

After restart: new tokens are signed with `v2`. Old `v1` tokens are still
verified (key map still contains `v1`).

**Step 4 — Wait for token TTL to expire**

Wait at least as long as `JWT_ACCESS_TOKEN_EXPIRES` (default 15 minutes) plus
`JWT_REFRESH_TOKEN_EXPIRES` (default 7 days). After that window, no valid token
signed with `v1` can exist.

**Step 5 — Remove the old key**

```bash
JWT_SECRET_KEY={"v2": "<NEW_KEY>"}
JWT_CURRENT_KID=v2
```

Rolling restart again. `v1` is now rejected.

**Step 6 — Purge revoked token table (optional)**

All rows signed with `v1` are now expired. The nightly prune task removes them
automatically. To purge immediately:

```bash
flask shell
>>> from src.tasks.token_cleanup_tasks import prune_revoked_tokens
>>> prune_revoked_tokens.apply()
```

### 1.2 Hard cutover (if `kid` versioning is NOT deployed)

All active sessions are invalidated. Warn users 30 minutes before.

```bash
# 1. Generate new key
NEW_KEY=$(python -c "import secrets; print(secrets.token_hex(64))")

# 2. Update secret in your secrets manager / .env
JWT_SECRET_KEY=$NEW_KEY

# 3. Rolling restart
kubectl rollout restart deployment/aura-backend

# 4. All existing tokens are now invalid. Users must log in again.
```

---

## 2. TOTP Encryption Key rotation

**Environment variable:** `TOTP_ENCRYPTION_KEY`  
**Impact:** TOTP secrets for all users with 2FA enabled are encrypted at rest
using Fernet (AES-128-CBC). Rotating this key requires re-encrypting every row.

### Prerequisites

- `TOTP_ENCRYPTION_KEY` must be a URL-safe base64-encoded 32-byte Fernet key.
- Generate a new key: `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`

### Procedure

**Step 1 — Generate the new Fernet key**

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# e.g. dGhpcyBpcyBhIHRlc3Qga2V5IGZvciBkZW1v...
```

**Step 2 — Run the re-encryption migration script**

This script must run while the application is quiesced (maintenance window) OR
while using Fernet's `MultiFernet` to support both old and new keys simultaneously.

```python
# backend/scripts/rotate_totp_key.py
# Usage: TOTP_OLD_KEY=<old> TOTP_NEW_KEY=<new> python rotate_totp_key.py

import os
from cryptography.fernet import Fernet, MultiFernet

OLD_KEY = os.environ['TOTP_OLD_KEY'].encode()
NEW_KEY = os.environ['TOTP_NEW_KEY'].encode()

f_old = Fernet(OLD_KEY)
f_new = Fernet(NEW_KEY)
# MultiFernet tries old key first so existing ciphertext still decrypts
mf = MultiFernet([f_new, f_old])

# --- Run inside Flask app context ---
from src.app import create_app
from src.models import db
from src.models.user import User

app = create_app('production')
with app.app_context():
    users = User.query.filter(User.totp_secret.isnot(None)).all()
    migrated = 0
    for user in users:
        try:
            plaintext = f_old.decrypt(user.totp_secret.encode())
            user.totp_secret = f_new.encrypt(plaintext).decode()
            migrated += 1
        except Exception as e:
            print(f'WARN: could not re-encrypt TOTP for user {user.id}: {e}')
    db.session.commit()
    print(f'Re-encrypted {migrated} TOTP secrets.')
```

```bash
TOTP_OLD_KEY=<old_key> TOTP_NEW_KEY=<new_key> python backend/scripts/rotate_totp_key.py
```

**Step 3 — Update the environment variable**

```bash
TOTP_ENCRYPTION_KEY=<new_key>
```

**Step 4 — Rolling restart**

```bash
kubectl rollout restart deployment/aura-backend
```

**Step 5 — Verify**

Log in as a test user with 2FA enabled and confirm TOTP codes are accepted.

---

## 3. Webhook Secret rotation

**Environment variables:**

| Variable | Used by |
|---|---|
| `ADERM_WEBHOOK_SECRET` | ADERM → AURA document push |
| `PRERAT_WEBHOOK_SECRET` | PreRat → AURA sync callbacks |
| `INTEGRATION_SHARED_SECRET` | Generic third-party integrations |

**Impact:** The receiving endpoint (`_verify_webhook()`) will reject any request
signed with the old secret. External senders must be updated before the old
secret is removed.

### Zero-downtime rotation procedure

AURA's webhook verifier compares HMAC-SHA256 signatures. To rotate without dropping
legitimate deliveries:

**Step 1 — Generate a new secret**

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

**Step 2 — Temporarily accept both old and new secrets**

Edit `backend/src/api/integrations.py` → `_verify_webhook()` to accept
signatures from either key:

```python
# Dual-key acceptance window (temporary, remove after cutover)
sig_old = hmac.new(old_secret.encode(), body, 'sha256').hexdigest()
sig_new = hmac.new(new_secret.encode(), body, 'sha256').hexdigest()
if not (hmac.compare_digest(sig_old, provided) or
        hmac.compare_digest(sig_new, provided)):
    abort(401, 'Invalid webhook signature')
```

**Step 3 — Deploy the dual-key verifier**

```bash
kubectl rollout restart deployment/aura-backend
```

**Step 4 — Update the sending system**

Configure ADERM / PreRat / the external sender to sign with the new secret.
Verify in logs that incoming webhooks show `sig=new_key_signature`.

**Step 5 — Remove dual-key acceptance and set `NEW_SECRET` only**

Revert the temporary change, update the env var:

```bash
ADERM_WEBHOOK_SECRET=<new_secret>
```

Deploy:

```bash
kubectl rollout restart deployment/aura-backend
```

**Step 6 — Confirm**

Trigger a test webhook delivery and verify it succeeds. Check the
`webhook_delivery_logs` table for `status=delivered`.

---

## 4. Database Password rotation

**Environment variable:** `DATABASE_URL` (contains password in connection string)

**Procedure**

1. Create the new password in PostgreSQL:
   ```sql
   ALTER USER aura_user PASSWORD '<new_password>';
   ```
2. Update `DATABASE_URL` in your secrets manager:
   ```
   postgresql://aura_user:<new_password>@db-host:5432/aura
   ```
3. Rolling restart (`kubectl rollout restart` or Gunicorn HUP).
4. SQLAlchemy connection pool will drain old connections within one pool cycle
   (`SQLALCHEMY_POOL_RECYCLE` seconds, default 3600). To drain immediately:
   ```bash
   # Send HUP twice to force pool refresh on gunicorn
   kill -HUP $(cat gunicorn.pid)
   sleep 5
   kill -HUP $(cat gunicorn.pid)
   ```

---

## 5. Redis / Broker password rotation

**Environment variables:** `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`

Redis AUTH password changes take effect on the next `AUTH` command, which happens
at connection establishment. Existing connections using the old password continue
until they are closed.

1. Set new password in `redis.conf`: `requirepass <new_password>`
2. Reload Redis config: `redis-cli CONFIG SET requirepass <new_password>`
3. Update `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` in env.
4. Rolling restart the Flask backend and Celery workers.

---

## 6. General checklist

Use this checklist for every secret rotation:

- [ ] New secret generated with cryptographically secure randomness (`secrets` module or equivalent)
- [ ] New secret stored in secrets manager (Vault / AWS SM) — never committed to git
- [ ] `.env.example` placeholder updated if the variable is new or renamed
- [ ] Dual-acceptance window deployed before sending system is updated (where applicable)
- [ ] All application instances restarted after secret is live
- [ ] Post-rotation smoke test performed (login, 2FA, webhook delivery)
- [ ] Rotation date and operator recorded in the change-management system
- [ ] Old secret revoked / deleted from secrets manager after confirmation
- [ ] `secret-rotation.md` updated with actual date under "Last reviewed"
