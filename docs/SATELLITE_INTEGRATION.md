# AURA Satellite Integration Guide
### Production Reference — RHEL 9 / Docker / Nginx

**Audience:** Dev team · Integration team · DevOps · Super Admin  
**Last updated:** 2026-04-23  
**Stack:** AURA EPI v1 · Flask 3 · React 18 · PostgreSQL 16 · Redis 7 · Ollama (Qwen 2.5)

---

## Table of Contents

1. [System Architecture Overview](#1-system-architecture-overview)
2. [Deployment Topology](#2-deployment-topology)
3. [Launching AURA (Standalone)](#3-launching-aura-standalone)
4. [Authentication — Shared JWT Model](#4-authentication--shared-jwt-model)
5. [ADERM Integration](#5-aderm-integration)
6. [PreRat Integration](#6-prerat-integration)
7. [ARat Integration](#7-arat-integration)
8. [Forma (ECAP) Integration](#8-forma-ecap-integration)
9. [Triggering AURA AI Agents from Satellite Apps](#9-triggering-aura-ai-agents-from-satellite-apps)
10. [Launching Satellite Apps Separately](#10-launching-satellite-apps-separately)
11. [Maximizing Integration Value](#11-maximizing-integration-value)
12. [Future: RADAR Dashboard](#12-future-radar-dashboard)
13. [Quick Reference — Ports, URLs, and Networks](#13-quick-reference--ports-urls-and-networks)

---

## 1. System Architecture Overview

AURA is the **central intelligence hub**. All satellite applications orbit it — they either push data in, pull data out, or both. AURA owns the users, the JWT tokens, the AI agents, and the audit evidence vault.

```
┌─────────────────────────────────────────────────────────────┐
│                      RHEL 9 Linux Server                    │
│                    Nginx Reverse Proxy                      │
│   ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌─────────────┐    │
│   │  ADERM   │ │  PreRat  │ │   ARat   │ │    Forma    │    │
│   │  :8001   │ │  :8002   │ │  :8004   │ │    :8003    │    │
│   └────┬─────┘ └────┬─────┘ └────┬─────┘ └──────┬──────┘    │
│        │             │            │               │         │
│        └─────────────┴────────────┴───────────────┘         │
│                              │                              │
│                    ┌─────────▼──────────┐                   │
│                    │   AURA Backend     │                   │
│                    │   Flask :5000      │                   │
│                    │   (aura-backend)   │                   │
│                    └────────┬───────────┘                   │
│              ┌──────────────┼──────────────┐                │
│         ┌────▼────┐  ┌──────▼──────┐ ┌────▼─────┐           │
│         │Postgres │  │    Redis    │ │  Ollama  │           │
│         │  :5432  │  │    :6379    │ │  :11434  │           │
│         └─────────┘  └─────────────┘ └──────────┘           │
│                                                             │
│              All services on: aura-net (Docker bridge)      │
└─────────────────────────────────────────────────────────────┘
```

**Data flow summary:**

```
PreRat  ──[risk data]──────────────────────────────► AURA
ADERM   ──[webhook: approved document]─────────────► AURA ──[AI analysis]──► Evidence Vault
AURA   ◄──[audit findings]──────────────────────── ─── ──[two-way]──► ARat
AURA    ──[exception findings]─────────────────────► Forma ──[ECAP Excel]──► Email
```

---

## 2. Deployment Topology

### Docker Networks

All AURA services and all satellite apps run on the same Docker bridge network: **`aura-net`**.

Satellite apps join `aura-net` as an **external network** in their own `docker-compose.yml`. This lets them reach `aura-backend:5000` directly using Docker's internal DNS — no HTTP round-trip through Nginx, no firewall rules needed.

### Nginx Upstream Map

| App | Internal Docker host | Internal port | Public URL (Nginx) |
|-----|---------------------|---------------|--------------------|
| AURA Frontend | `aura-frontend` | 80 | `https://aura.ecobank.com` |
| AURA Backend | `aura-backend` | 5000 | `https://aura.ecobank.com/api/v1/` |
| ADERM | `aderm` | 8001 | `https://aderm.ecobank.com` |
| PreRat | `prerat` | 8002 | `https://prerat.ecobank.com` |
| Forma | `forma` | 8003 | `https://forma.ecobank.com` |
| ARat | `arat` | 8004 | `https://arat.ecobank.com` |
| RADAR (future) | `radar` | 8005 | `https://radar.ecobank.com` |

> **If you do not have DNS yet:** replace every `ecobank.com` reference with the server's IP address and add `--add-host` entries or `/etc/hosts` records on each container so they can resolve each other.

---

## 3. Launching AURA (Standalone)

AURA runs entirely from its own `docker-compose.yml` at the repo root.

### First-time setup

```bash
# 1. Clone the repo
git clone <aura-repo-url> /usr/app/aura
cd /usr/app/aura/Aura

# 2. Copy and fill in environment variables
cp backend/.env.example backend/.env
# Edit backend/.env — set DB_PASSWORD, JWT_SECRET_KEY, etc.

# 3. Create the studio volume directory (agents + skills hot-reload)
mkdir -p /usr/app/aura/studio/agents/core
mkdir -p /usr/app/aura/studio/agents/custom
mkdir -p /usr/app/aura/studio/skills

# 4. Build and start the full stack
docker compose up -d --build

# 5. Run database migrations
docker exec aura-backend flask db upgrade

# 6. Pull the Ollama model (only needed once; model is persisted in ollama_models volume)
docker exec aura-ollama ollama pull qwen2.5:7b-instruct
```

### Day-to-day commands

```bash
# Start all AURA services
docker compose up -d

# Stop all AURA services (data preserved)
docker compose down

# Restart only the backend (after code change)
docker compose restart aura-backend

# View live logs
docker compose logs -f aura-backend
docker compose logs -f aura-worker

# Check health of all services
docker compose ps

# Full teardown including volumes (DESTRUCTIVE — wipes the database)
docker compose down -v
```

### Verifying AURA is healthy

```bash
curl http://localhost:5000/health
# Expected: {"status": "healthy", ...}
```

---

## 4. Authentication — Shared JWT Model

All satellite apps use **AURA's users and AURA's JWT tokens**. There is no separate user database per app.

### How it works

1. User opens any satellite app (ADERM, PreRat, ARat, or Forma).
2. The satellite app redirects (or deep-links) to AURA's login page, **or** the satellite app calls AURA's login endpoint itself and stores the returned JWT.
3. Every subsequent API call from the satellite app to AURA carries the JWT in the `Authorization` header.
4. AURA's `require_auth` middleware validates the JWT on every request.

### Getting a token (satellite app perspective)

```
POST https://aura.ecobank.com/api/v1/auth/login
Content-Type: application/json

{
  "username": "john.doe",
  "password": "UserPassword123"
}
```

**Response:**
```json
{
  "token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "user": {
    "id": "...",
    "username": "john.doe",
    "role": "auditor",
    "department": "Internal Audit"
  }
}
```

### Using the token

```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

Add this header to **every request** the satellite app makes to AURA's API.

### Token lifetime and refresh

- Tokens expire after the period configured in `JWT_ACCESS_TOKEN_EXPIRES` in `backend/.env` (default: 24 hours).
- When a satellite app receives a `401 Unauthorized` response, it should redirect the user back to the AURA login page to re-authenticate.
- There is no silent token refresh endpoint in v1; implement it by catching 401s and re-directing to login.

### Role-based access

AURA enforces roles on every endpoint. Satellite apps must ensure the logged-in user has the appropriate role before calling protected endpoints:

| Role | What they can do |
|------|-----------------|
| `super_admin` | Everything, including agent management |
| `audit_head` | All audit operations, approve documents |
| `auditor` | Create/edit audits, read evidence |
| `auditee` | Submit documents via ADERM only |

---

## 5. ADERM Integration

**ADERM** (Audit Document Exchange and Request Management) is the source of truth for all audit evidence. When an auditor approves a document in ADERM, ADERM fires a webhook to AURA. AURA receives the document, stores it in the Evidence Vault, and triggers AI agents to analyze it.

### Integration type: Inbound webhook (ADERM → AURA)

### Step 1: Register ADERM's webhook secret in AURA

In AURA's `backend/.env`:
```
ADERM_WEBHOOK_SECRET=<a-long-random-string-shared-with-aderm>
```

### Step 2: ADERM fires the webhook on document approval

When an auditor approves a document request in ADERM, ADERM must POST to:

```
POST https://aura.ecobank.com/api/v1/evidence/webhook
Content-Type: application/json
X-ADERM-Signature: sha256=<hmac-sha256 of body using shared secret>
X-ADERM-Event: document.approved

{
  "event": "document.approved",
  "document_request_id": "DR-2024-00123",
  "audit_id": "AUD-2024-0045",
  "document_type": "bank_statement",
  "filename": "Q3_2024_bank_statement.pdf",
  "file_url": "https://aderm.ecobank.com/files/DR-2024-00123/Q3_2024_bank_statement.pdf",
  "submitted_by": "jane.auditee@ecobank.com",
  "approved_by": "john.auditor@ecobank.com",
  "approved_at": "2024-11-15T09:30:00Z",
  "metadata": {
    "period": "Q3 2024",
    "department": "Treasury"
  }
}
```

### Step 3: AURA processes the webhook

AURA will:
1. Verify the HMAC signature against `ADERM_WEBHOOK_SECRET`.
2. Download the document from `file_url` (ADERM must allow AURA's IP).
3. Store it in the Evidence Vault linked to the `audit_id`.
4. Enqueue a Celery task to run AI agents against the document.
5. Return `202 Accepted` immediately (processing is async).

**ADERM must treat a `202` as success.** Any other status code should trigger a retry with exponential backoff.

### ADERM webhook retry policy (recommended)

```
Attempt 1: immediate
Attempt 2: 30 seconds later
Attempt 3: 2 minutes later
Attempt 4: 10 minutes later
Give up and alert ops after attempt 4.
```

### Signature verification (how AURA validates ADERM's webhook)

```python
import hashlib, hmac

def verify_aderm_signature(payload_bytes: bytes, signature_header: str, secret: str) -> bool:
    expected = "sha256=" + hmac.new(
        secret.encode(), payload_bytes, hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(expected, signature_header)
```

### Accessing evidence from AURA (ADERM pulling back)

```
GET /api/v1/evidence?audit_id=AUD-2024-0045
Authorization: Bearer <token>
```

### Internal Docker URL (server-to-server, bypasses Nginx)

```
http://aura-backend:5000/api/v1/evidence/webhook
```

Use this URL in ADERM's Docker configuration so the webhook never leaves the server.

---

## 6. PreRat Integration

**PreRat** (Pre-Risk Assessment Tool) scopes audits before they begin by scoring risk across 8 categories on 1–5 scales.

### Current integration: SSO link-out

PreRat is accessed from AURA via a button/link that carries the user's AURA session token as a URL parameter. PreRat receives the token, verifies it by calling AURA's token-check endpoint, and uses the user's identity.

#### Link-out URL format (AURA → PreRat)

```
https://prerat.ecobank.com/?aura_token=<jwt>&audit_id=<audit_id>&return_url=https://aura.ecobank.com/audits/<audit_id>
```

#### PreRat verifying the token

```
GET https://aura.ecobank.com/api/v1/auth/verify
Authorization: Bearer <jwt>
```

Response:
```json
{
  "valid": true,
  "user": { "id": "...", "username": "...", "role": "auditor" }
}
```

If `valid` is `false`, PreRat must reject the session and redirect to AURA's login page.

### Planned integration: Risk assessment push (PreRat → AURA)

When a Pre-Risk Assessment is completed in PreRat, it should POST the results to AURA so AI agents know which areas to prioritize before fieldwork starts.

**Planned endpoint (implement in AURA v2):**

```
POST /api/v1/audits/<audit_id>/risk-assessment
Authorization: Bearer <token>
Content-Type: application/json

{
  "assessment_id": "PRA-2024-00078",
  "audit_id": "AUD-2024-0045",
  "assessed_by": "john.auditor@ecobank.com",
  "assessment_date": "2024-10-01",
  "risk_categories": {
    "strategic":      { "likelihood": 3, "impact": 4, "score": 12 },
    "operational":    { "likelihood": 4, "impact": 5, "score": 20 },
    "financial":      { "likelihood": 2, "impact": 5, "score": 10 },
    "compliance":     { "likelihood": 3, "impact": 4, "score": 12 },
    "cybersecurity":  { "likelihood": 4, "impact": 5, "score": 20 },
    "reputational":   { "likelihood": 2, "impact": 3, "score":  6 },
    "environmental":  { "likelihood": 1, "impact": 2, "score":  2 },
    "legal":          { "likelihood": 3, "impact": 4, "score": 12 }
  },
  "overall_risk_score": 94,
  "overall_risk_rating": "HIGH",
  "focus_areas": ["operational", "cybersecurity"],
  "notes": "Treasury division flagged for elevated operational risk."
}
```

**What AURA does with it:** Stores the assessment against the audit record and injects the `focus_areas` and `overall_risk_rating` into the AI agents' context prompts, so agent analysis is weighted toward high-risk areas.

---

## 7. ARat Integration

**ARat** (Annual Risk Assessment Tool) generates organization-wide risk profiles and the next year's audit plan.

### Integration type: Full two-way sync

#### Direction 1: AURA → ARat (push completed audit data)

When an audit is marked complete in AURA, AURA calls ARat's ingest endpoint.

**AURA calls this endpoint on ARat:**

```
POST http://arat:8004/api/aura/audits
Authorization: Bearer <service-account-token>
Content-Type: application/json

{
  "audit_id": "AUD-2024-0045",
  "audit_type": "financial_audit",
  "entity": "Treasury Division",
  "period": "2024-Q3",
  "completed_at": "2024-12-01T17:00:00Z",
  "overall_rating": "SATISFACTORY",
  "findings_count": 12,
  "high_risk_findings": 3,
  "medium_risk_findings": 6,
  "low_risk_findings": 3,
  "key_findings": [
    {
      "finding_id": "FND-2024-00312",
      "category": "financial",
      "risk_level": "HIGH",
      "title": "Segregation of duties gap in payment approvals",
      "recommendation": "Implement dual-approval for payments above GHS 50,000"
    }
  ],
  "auditors": ["john.doe", "jane.smith"],
  "compliance_frameworks": ["PCI DSS", "ISO 27001"]
}
```

**How to configure this in AURA:** Set the ARat base URL in `backend/.env`:
```
ARAT_BASE_URL=http://arat:8004
ARAT_SERVICE_TOKEN=<shared service account token>
```

The AURA Celery worker fires this call automatically when an audit transitions to `complete` status.

#### Direction 2: ARat → AURA (push next year's audit plan)

When ARat generates the annual plan, it pushes it to AURA so the AI scheduling engine knows what audits are coming.

**ARat calls this endpoint on AURA:**

```
POST https://aura.ecobank.com/api/v1/audits/import-plan
Authorization: Bearer <service-account-token>
Content-Type: application/json

{
  "plan_year": 2025,
  "generated_at": "2024-12-15T10:00:00Z",
  "generated_by": "ARat v2.1",
  "planned_audits": [
    {
      "title": "Treasury Division Financial Audit",
      "audit_type": "financial_audit",
      "entity": "Treasury Division",
      "planned_start": "2025-02-01",
      "planned_end": "2025-02-28",
      "risk_priority": "HIGH",
      "assigned_lead": "john.doe",
      "estimated_effort_days": 20,
      "compliance_scope": ["PCI DSS", "SWIFT CSP"]
    }
  ]
}
```

AURA stores the plan and uses it to pre-configure AI agent focus areas and resource allocation suggestions.

**Internal Docker URL (ARat → AURA):**
```
http://aura-backend:5000/api/v1/audits/import-plan
```

#### Service account token for machine-to-machine calls

Create a dedicated service account in AURA for each satellite app that needs to make server-to-server calls:

```
POST /api/v1/auth/service-account
Authorization: Bearer <super-admin-token>
Content-Type: application/json

{
  "name": "arat-sync-service",
  "role": "audit_head",
  "description": "ARat two-way sync service account"
}
```

Store the returned token in ARat's environment variables. Rotate it every 90 days.

---

## 8. Forma (ECAP) Integration

**Forma** (ECAP Exception Closure Action Plan Generator) transforms AURA's audit exception findings into standardized Excel templates and distributes them by email.

### Integration type: AURA pushes findings to Forma; Forma pulls detail on demand

### Step 1: AURA triggers Forma when exceptions are ready

When an auditor marks exception findings as ready for ECAP in AURA, AURA posts them to Forma:

**AURA calls this endpoint on Forma:**

```
POST http://forma:8003/api/aura/exceptions
Authorization: Bearer <service-account-token>
Content-Type: application/json

{
  "audit_id": "AUD-2024-0045",
  "audit_title": "Treasury Division Financial Audit Q3 2024",
  "entity": "Treasury Division",
  "audit_lead": "john.doe@ecobank.com",
  "exceptions": [
    {
      "finding_id": "FND-2024-00312",
      "exception_number": "EXC-001",
      "category": "Financial Controls",
      "risk_level": "HIGH",
      "criteria": "GHS payment dual-approval policy (Policy FIN-2022-14)",
      "condition": "17 payments above GHS 50,000 approved by a single officer during Q3.",
      "cause": "System control bypass allowed by IT during a maintenance window.",
      "effect": "Potential unauthorized payment risk of GHS 4.2M.",
      "recommendation": "Implement hard dual-approval control in the payments system.",
      "management_response_due": "2025-01-15",
      "responsible_officer": "treasury.head@ecobank.com",
      "department": "Treasury"
    }
  ],
  "aura_callback_url": "http://aura-backend:5000/api/v1/findings/FND-2024-00312/ecap-status"
}
```

**What Forma does with it:**
1. AI maps each exception to ECAP template fields.
2. Auditor reviews and approves the AI mapping in Forma's UI.
3. Forma generates the Excel file.
4. Forma emails it to `responsible_officer` and cc's `audit_lead`.
5. Forma calls `aura_callback_url` to update AURA with the ECAP status.

### Step 2: Forma calls back to AURA with status

```
POST http://aura-backend:5000/api/v1/findings/<finding_id>/ecap-status
Authorization: Bearer <service-account-token>
Content-Type: application/json

{
  "finding_id": "FND-2024-00312",
  "ecap_reference": "ECAP-2024-00312",
  "status": "distributed",
  "distributed_at": "2024-12-02T14:00:00Z",
  "distributed_to": ["treasury.head@ecobank.com"],
  "excel_filename": "ECAP_FND-2024-00312_Treasury.xlsx"
}
```

AURA stores this and marks the finding as `ecap_distributed` in the audit record.

### Configure Forma's AURA connection

In Forma's `.env`:
```
AURA_BASE_URL=http://aura-backend:5000
AURA_SERVICE_TOKEN=<forma-service-account-token>
AURA_NETWORK=aura-net
```

---

## 9. Triggering AURA AI Agents from Satellite Apps

AI agent execution is internal to AURA — agents are not directly callable from outside. However, satellite apps can **indirectly trigger agent analysis** by hitting AURA's document processing or audit-event endpoints, which internally enqueue agent execution.

### Triggering document analysis (e.g., ADERM after upload)

```
POST /api/v1/docs/<document_id>/analyze
Authorization: Bearer <token>
Content-Type: application/json

{
  "document_type": "bank_statement",
  "audit_id": "AUD-2024-0045",
  "priority": "high"
}
```

AURA will:
1. Find all agents whose triggers match `document_type: bank_statement`.
2. Run them asynchronously via Celery.
3. Store results in the `ai_analyses` table linked to the document and audit.

### Polling for agent results

```
GET /api/v1/docs/<document_id>/analyses
Authorization: Bearer <token>
```

Response:
```json
{
  "analyses": [
    {
      "id": "...",
      "agentId": "financial-analysis-agent-001",
      "agentName": "Financial Statement Analyser",
      "analysisText": "...",
      "confidenceScore": 0.87,
      "executionTimeMs": 4320,
      "createdAt": "2024-11-15T09:35:12Z"
    }
  ]
}
```

### Using WebSocket for real-time agent status (advanced)

AURA exposes a WebSocket at `wss://aura.ecobank.com/api/ws`. Satellite apps can subscribe to events on an audit to get real-time agent completion notifications instead of polling.

```javascript
const ws = new WebSocket('wss://aura.ecobank.com/api/ws');
ws.onopen = () => {
  ws.send(JSON.stringify({
    type: 'subscribe',
    channel: 'audit:AUD-2024-0045',
    token: '<jwt>'
  }));
};
ws.onmessage = (event) => {
  const msg = JSON.parse(event.data);
  if (msg.type === 'agent.completed') {
    console.log('Agent finished:', msg.agentId, 'confidence:', msg.confidenceScore);
  }
};
```

---

## 10. Launching Satellite Apps Separately

Each satellite app has its own `docker-compose.yml`. They join the existing `aura-net` as an **external network** so they can reach `aura-backend:5000` directly without going through Nginx.

### Template `docker-compose.yml` for any satellite app

```yaml
# Example: aderm/docker-compose.yml
services:
  aderm:
    build: .
    container_name: aderm
    restart: unless-stopped
    ports:
      - "8001:8001"          # matches nginx.conf upstream aderm:8001
    environment:
      AURA_BASE_URL: http://aura-backend:5000   # internal Docker DNS
      AURA_WEBHOOK_SECRET: <shared-secret>
      AURA_SERVICE_TOKEN: <aderm-service-account-token>
      APP_PORT: 8001
    networks:
      - aura-net             # JOIN the existing AURA network

networks:
  aura-net:
    external: true           # DO NOT create — use the existing one
    name: aura_aura-net      # Docker prefixes compose project name to network name
```

> **Network name note:** Docker Compose prefixes the network name with the project name. If AURA's compose project is named `aura` (set by the directory name or `COMPOSE_PROJECT_NAME`), the actual Docker network is `aura_aura-net`. Confirm with: `docker network ls | grep aura`

### Starting a satellite app

```bash
cd /usr/app/aderm
docker compose up -d --build

# Verify it joined the AURA network
docker network inspect aura_aura-net | grep aderm
```

### Starting satellite apps in order (recommended boot sequence)

```bash
# 1. AURA first — everything depends on it
cd /usr/app/Aura && docker compose up -d
# Wait for health: docker compose ps

# 2. Satellites — order among them does not matter
cd /usr/app/aderm  && docker compose up -d
cd /usr/app/prerat && docker compose up -d
cd /usr/app/arat   && docker compose up -d
cd /usr/app/forma  && docker compose up -d
```

### Stopping a satellite app without affecting AURA

```bash
cd /usr/app/aderm
docker compose down    # stops aderm only; AURA keeps running
```

### Stopping everything cleanly

```bash
cd /usr/app/forma  && docker compose down
cd /usr/app/arat   && docker compose down
cd /usr/app/prerat && docker compose down
cd /usr/app/aderm  && docker compose down
cd /usr/app/Aura   && docker compose down   # AURA last
```

### Environment variables every satellite app must set

| Variable | Value | Purpose |
|----------|-------|---------|
| `AURA_BASE_URL` | `http://aura-backend:5000` | Internal API calls |
| `AURA_PUBLIC_URL` | `https://aura.ecobank.com` | Browser redirect URLs |
| `AURA_SERVICE_TOKEN` | `<service-account-jwt>` | M2M authentication |
| `AURA_WEBHOOK_SECRET` | `<shared-secret>` | HMAC signature verification |

---

## 11. Maximizing Integration Value

### 11.1 Use the internal Docker URL for all server-to-server calls

Never route machine-to-machine API calls through Nginx. Use `http://aura-backend:5000` directly. This:
- Eliminates Nginx latency and TLS overhead for internal traffic.
- Bypasses rate limiting configured for external clients.
- Works even if Nginx is restarting.

```
# Good — server to server
AURA_BASE_URL=http://aura-backend:5000

# Bad — routes through Nginx unnecessarily
AURA_BASE_URL=https://aura.ecobank.com
```

### 11.2 Always carry the JWT — never hardcode credentials

Satellite apps must never store usernames and passwords for AURA. Store a **service account JWT** obtained once from the Super Admin and rotated every 90 days. If the JWT expires, the satellite app should log a clear error (not silently fail) and alert ops.

### 11.3 Handle 401 and 403 explicitly

- **401 Unauthorized** — token is missing or expired. Redirect user to AURA login or refresh the service token.
- **403 Forbidden** — user is authenticated but does not have the required role. Show a clear "You do not have permission" message with instructions to contact the audit head.

### 11.4 Webhook reliability — always return 202 fast, process async

Satellite apps calling AURA's webhook endpoint must receive a response within 5 seconds or retry. AURA's webhook handler returns `202 Accepted` immediately and processes the document in the background via Celery. Do not wait for analysis results synchronously.

### 11.5 Respect AURA's rate limits

AURA's Nginx is configured with:
- `api_limit`: 10 requests/second per IP (burst 20)
- `auth_limit`: 5 requests/second per IP for `/auth` endpoints

Satellite apps doing bulk operations (e.g., ARat pushing 50 audit records at once) must implement their own rate limiter: **max 8 requests/second**, with exponential backoff on `429 Too Many Requests`.

```python
import time, requests

def aura_post_with_retry(url, payload, token, max_retries=4):
    for attempt in range(max_retries):
        resp = requests.post(url, json=payload,
                             headers={"Authorization": f"Bearer {token}"})
        if resp.status_code == 429:
            wait = 2 ** attempt          # 1s, 2s, 4s, 8s
            time.sleep(wait)
            continue
        return resp
    raise Exception(f"AURA rate limit exceeded after {max_retries} retries")
```

### 11.6 Use audit_id as the universal join key

Every object in every satellite app that relates to a specific audit must carry the `audit_id` from AURA. This is the primary foreign key that lets AURA correlate data across systems. Never invent your own audit reference numbers — always use the one AURA assigned.

### 11.7 Pre-fetch and cache reference data

Satellite apps should cache the following AURA reference data locally (refresh every 15 minutes):
- List of active audits: `GET /api/v1/audits?status=active`
- List of users: `GET /api/v1/users`
- List of audit types and document types

This avoids hammering AURA's API for data that rarely changes.

### 11.8 Surface AI analysis results back to users

The most impactful integration pattern: after AURA's agents analyze a document, display the results in the satellite app that originated the document. For example:
- ADERM can show a sidebar: "AURA AI Analysis: 3 findings (1 HIGH, 2 MEDIUM) — View in AURA"
- Forma can pre-fill ECAP fields with AURA's AI-extracted condition/cause/effect text

Use `GET /api/v1/docs/<document_id>/analyses` (poll every 10 seconds for up to 5 minutes, or use WebSocket for real-time updates).

### 11.9 Link back to AURA from every satellite app

Every satellite app's UI should have a persistent "Open in AURA" link that takes the user directly to the relevant audit or document in AURA:

```
https://aura.ecobank.com/audits/<audit_id>
https://aura.ecobank.com/audits/<audit_id>/evidence
https://aura.ecobank.com/findings/<finding_id>
```

Pass the user's current JWT as a query parameter so AURA can auto-authenticate them:
```
https://aura.ecobank.com/audits/AUD-2024-0045?token=<jwt>
```

---

## 12. Future: RADAR Dashboard

**RADAR** will be a React + Grafana dashboard providing real-time operational intelligence across the entire audit ecosystem. It will consume data from AURA's API and AURA's PostgreSQL database.

### Planned RADAR connections to AURA

#### 12.1 REST API polling (React frontend)

RADAR's React frontend polls AURA for high-level metrics:

```
GET /api/v1/system/metrics
Authorization: Bearer <service-account-token>
```

Planned response:
```json
{
  "active_audits": 12,
  "pending_evidence": 34,
  "ai_analyses_today": 87,
  "agent_success_rate_7d": 0.94,
  "avg_agent_execution_ms": 3200,
  "open_findings": 156,
  "ecap_overdue": 8
}
```

#### 12.2 Grafana data source — PostgreSQL direct read

Grafana connects directly to AURA's PostgreSQL with a **read-only** service user. Configure in Grafana:

```
Host: db:5432        (or server IP:5432 if Grafana is on a different machine)
Database: aura_db
User: radar_readonly
Password: <read-only password>
SSL Mode: require
```

Create the read-only user in PostgreSQL:
```sql
CREATE USER radar_readonly WITH PASSWORD '<password>';
GRANT CONNECT ON DATABASE aura_db TO radar_readonly;
GRANT USAGE ON SCHEMA public TO radar_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO radar_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO radar_readonly;
```

**Tables RADAR will query:** `audits`, `findings`, `ai_analyses`, `agent_execution_logs`, `documents`, `evidence`.

#### 12.3 RADAR joining aura-net

RADAR's `docker-compose.yml` joins `aura-net` exactly like the other satellite apps (see Section 10). Add RADAR's upstream to Nginx:

```nginx
upstream radar_app {
    server radar:8005 max_fails=3 fail_timeout=30s;
    keepalive 16;
}
```

---

## 13. Quick Reference — Ports, URLs, and Networks

### Internal Docker URLs (server-to-server, fastest path)

| Service | Internal URL |
|---------|-------------|
| AURA API | `http://aura-backend:5000` |
| ADERM | `http://aderm:8001` |
| PreRat | `http://prerat:8002` |
| Forma | `http://forma:8003` |
| ARat | `http://arat:8004` |
| RADAR (future) | `http://radar:8005` |

### Public URLs (user-facing, through Nginx)

| Service | Public URL |
|---------|-----------|
| AURA | `https://aura.ecobank.com` |
| AURA API | `https://aura.ecobank.com/api/v1/` |
| ADERM | `https://aderm.ecobank.com` |
| PreRat | `https://prerat.ecobank.com` |
| Forma | `https://forma.ecobank.com` |
| ARat | `https://arat.ecobank.com` |

### AURA API endpoints used by satellite apps

| Endpoint | Method | Who uses it |
|----------|--------|-------------|
| `/api/v1/auth/login` | POST | All satellite apps (user auth) |
| `/api/v1/auth/verify` | GET | PreRat (token verification) |
| `/api/v1/evidence/webhook` | POST | ADERM (document approved webhook) |
| `/api/v1/evidence?audit_id=` | GET | ADERM (fetch evidence list) |
| `/api/v1/audits/<id>/risk-assessment` | POST | PreRat (push risk scores) |
| `/api/v1/audits/import-plan` | POST | ARat (push annual plan) |
| `/api/v1/audits` | GET | ARat, RADAR (fetch audit list) |
| `/api/v1/docs/<id>/analyze` | POST | ADERM, AURA internal |
| `/api/v1/docs/<id>/analyses` | GET | ADERM, Forma (poll AI results) |
| `/api/v1/findings/<id>/ecap-status` | POST | Forma (callback after ECAP) |
| `/api/v1/system/metrics` | GET | RADAR |

### Docker network

```bash
# Confirm AURA network name
docker network ls | grep aura

# Inspect which containers are on the network
docker network inspect aura_aura-net

# Manually connect a running container (if needed)
docker network connect aura_aura-net <container-name>
```

---

*For deployment issues, see `docs/DEPLOYMENT_LINUX.md`.  
For AURA's own runbook, see `docs/RUNBOOK.md`.  
For AI agent configuration, see `docs/SKILLS_AGENTS_STUDIO.md`.*
