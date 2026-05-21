# AURA ↔ ADERM Integration Guide

## Overview

ADERM integrates with AURA in two ways:

1. **SSO Authentication** - Users log in via AURA's identity system
2. **AI Document Analysis** - Documents are submitted to AURA for AI-powered analysis

This document covers both the **ADERM-side** (how ADERM integrates with AURA) and the **AURA-side** (how AURA receives and processes webhooks from ADERM).

---

## Part 1: AURA SSO Integration

### How It Works

```
User → ADERM Login Page → Redirect to AURA SSO → AURA Authenticates
                                                         ↓
                                    Redirect with Token ← AURA validates user
                                                         ↓
                              ADERM creates/updates user session
```

### Required AURA Configuration

AURA needs to be configured to redirect users back to ADERM after authentication.

**AURA Side (provided by AURA team):**
- `SSO_SECRET_KEY` - Shared secret for signing SSO tokens
- `INTEGRATION_SHARED_SECRET` - For HMAC validation

**ADERM Side - Environment Variables:**

```bash
# AURA Base URL (where AURA is hosted)
AURA_BASE_URL=https://aura.internal

# Shared secrets from AURA team
INTEGRATION_SHARED_SECRET=<secret_from_aura>
SSO_SECRET_KEY=<secret_from_aura>

# Your ADERM app identifier
ADERM_APP_ID=aderm
```

### SSO Callback Flow

1. User visits `https://aderm.ecobank.com/login`
2. ADERM redirects to `https://aura.internal/sso/login?redirect=https://aderm.ecobank.com/auth/sso-callback`
3. AURA shows login page, user authenticates
4. AURA redirects to `https://aderm.ecobank.com/auth/sso-callback?token=<signed_token>`
5. ADERM validates token, creates session, logs user in

### Disabling SSO (Dev/Demo Mode)

For development without AURA:
```bash
# Only works when NODE_ENV=development
ADER_DEV_SSO_BYPASS=true
```

---

## Part 2: AURA AI Document Analysis

### How It Works

```
Document Uploaded → ADERM submits to AURA → AURA analyzes (async)
                                                      ↓
                            AURA calls webhook → ADERM stores results
```

### Required Configuration

**ADERM Side:**

```bash
# Enable AI analysis
AURA_AI_ANALYSIS_ENABLED=true

# AURA API endpoint for document submission
AURA_BASE_URL=https://aura.internal

# Token for API authentication (from AURA team)
AURA_API_TOKEN=<token_from_aura>

# Secret for verifying webhook signatures (from AURA team)
AURA_ANALYSIS_WEBHOOK_SECRET=<secret_from_aura>

# Your public URL (AURA calls this for webhook)
ADERM_PUBLIC_URL=https://aderm.ecobank.com
```

**AURA Side:**

AURA needs to be configured with:
- ADERM's webhook URL: `https://aderm.ecobank.com/api/webhooks/aura/analysis`
- HMAC signing using `AURA_ANALYSIS_WEBHOOK_SECRET`

### Webhook Security

All inbound webhooks from AURA are verified:
1. Extract `X-ADERM-Timestamp` header
2. Compute HMAC-SHA256 of `timestamp.payload`
3. Compare with `X-ADERM-Signature` header
4. Reject if timestamp > 5 minutes old (replay protection)

### Graceful Degradation

If AURA is unavailable:
- Document upload **succeeds** (analysis is optional)
- Analysis is retried every 5 minutes via cron job
- Auditors can review documents manually

---

## Part 3: AURA Webhook Notifications

### How It Works

When AURA needs to notify ADERM of events (user changes, engagement updates), it calls ADERM's webhook endpoint.

**Environment Variable:**
```bash
AURA_WEBHOOK_URL=https://aura.internal/api/webhooks/aderm
```

When not set, ADERM runs in "stub mode" - logs webhook payloads but doesn't send outbound notifications.

---

## Part 3: AURA-Side Webhook Processing

### Overview

AURA receives webhooks from ADERM for document events. The processing includes:
- HMAC-SHA256 signature verification + replay protection (5-min window)
- Idempotency check (prevents duplicate documents)
- Async document parsing with Celery
- Retry with exponential backoff
- Dead-letter queue for permanent failures

### Endpoints (AURA-Side)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/integrations/webhooks/aderm/document-approved` | Receive approved documents |
| POST | `/api/integrations/webhooks/aderm/document-rejected` | Receive rejected documents |
| GET | `/api/integrations/system/aderm/reconciliation` | Dashboard with delivery status |
| POST | `/api/integrations/system/aderm/reconciliation/<id>/retry` | Manual retry for failed webhooks |
| GET | `/api/integrations/system/aderm/reconciliation/dead-letter` | List permanently failed webhooks |
| POST | `/api/integrations/system/aderm/reconciliation/dead-letter/<id>/reprocess` | Reprocess a dead-letter webhook |
| DELETE | `/api/integrations/system/aderm/reconciliation/dead-letter/<id>` | Discard a dead-letter entry |

### Webhook Lifecycle

```
received → processed (success)
         → failed → retried → (retry or dead_letter after 5 attempts)
         → rejected (bad payload, unknown audit - no retry)
         → dead_letter (permanent failure after max retries)
```

### Dead-Letter Queue

After 5 failed retry attempts (5m → 15m → 1h → 4h → 24h backoff), webhooks move to `dead_letter` status:
- View via `/system/aderm/reconciliation/dead-letter`
- Reprocess: reset to retry queue with fresh counter
- Discard: permanently remove corrupted entries

### AURA Environment Variables

```bash
# Required for ADERM integration
ADERM_WEBHOOK_SECRET=<shared-secret-from-aderm>
ADERM_URL=http://aderm.internal  # ADERM base URL for SSO redirect

# Optional: disable auto-parse per audit (default: enabled)
AURA_AUTO_PARSE_DOCUMENTS=false
```

### Document Download

AURA streams documents from ADERM's `external_url` during parsing:
- Timeout: 60s per download attempt
- Retry: 3 attempts with HTTP status code retry (500, 502, 503, 504)
- Large files: 8KB chunks to avoid memory issues

---

## Required Environment Variables Summary

### ADERM Side (for integrating with AURA)

| Variable | Required | Description |
|----------|----------|-------------|
| `AURA_BASE_URL` | Yes | Base URL of your AURA instance |
| `ADERM_APP_ID` | Yes | Your app identifier (e.g., "aderm") |
| `INTEGRATION_SHARED_SECRET` | Yes | From AURA team - HMAC signing |
| `SSO_SECRET_KEY` | Yes | From AURA team - SSO token validation |
| `AURA_WEBHOOK_URL` | No | AURA's webhook endpoint for notifications |
| `AURA_AI_ANALYSIS_ENABLED` | No | Set to "true" to enable AI analysis |
| `AURA_API_TOKEN` | If AI enabled | Token for AURA API authentication |
| `AURA_ANALYSIS_WEBHOOK_SECRET` | If AI enabled | For verifying inbound webhook signatures |
| `ADERM_PUBLIC_URL` | If AI enabled | Public URL for AURA to reach ADERM |

### AURA Side (for receiving ADERM webhooks)

| Variable | Required | Description |
|----------|----------|-------------|
| `ADERM_WEBHOOK_SECRET` | Yes | Shared secret for verifying ADERM webhook signatures |
| `ADERM_URL` | Yes | Base URL of ADERM for SSO redirect |
| `AURA_AUTO_PARSE_DOCUMENTS` | No | Set to "false" to disable auto-parsing of ADERM documents |

---

## Network Requirements

### For Air-Gapped Deployment

If AURA is on the same air-gapped network:

```bash
# Use internal network addresses
AURA_BASE_URL=http://aura-server.internal
ADERM_PUBLIC_URL=http://aderm-server.internal
```

Ensure:
- DNS resolves `aura-server.internal` and `aderm-server.internal`
- Or add entries to `/etc/hosts` on each server

### Firewall Rules

| Direction | From | To | Port | Purpose |
|-----------|------|-----|------|---------|
| Outbound | ADERM | AURA | 443 | Submit documents for AI analysis |
| Inbound | AURA | ADERM | 443 | Webhook callbacks |
| Outbound | ADERM | AURA | 443 | SSO redirect |

---

## Testing the Integration

### 1. Test SSO

```bash
# If AURA is running locally
curl "http://localhost:8080/auth?redirect=http://localhost:3000/auth/sso-callback"
```

### 2. Test AI Analysis

The `backend/src/__tests__/auraAnalysisIntegration.script.ts` script simulates the full flow:

```bash
cd backend
npx tsx src/__tests__/auraAnalysisIntegration.script.ts
```

### 3. Check Health Endpoint

```bash
curl http://localhost:3000/health | jq
```

Look for:
```json
{
  "aiAnalysisEnabled": true,
  "auraConfigured": true
}
```

### 4. Test AURA-Side Webhook Reception

```bash
# Send a test document-approved webhook to AURA
curl -X POST http://localhost:5000/api/integrations/webhooks/aderm/document-approved \
  -H "Content-Type: application/json" \
  -H "X-ADERM-Timestamp: $(date +%s)" \
  -H "X-ADERM-Signature: <hmac-sha256-signature>" \
  -d '{
    "auditId": "<audit-uuid>",
    "documentId": "aderm-doc-001",
    "documentName": "test_evidence.pdf",
    "documentUrl": "http://aderm.internal/download/test.pdf",
    "documentType": "evidence",
    "mimeType": "application/pdf",
    "fileSize": 1024,
    "approvedBy": "aderm-user-123",
    "approvedAt": "2026-04-08T10:00:00Z"
  }'
```

### 5. Check Reconciliation Dashboard

```bash
# View webhook delivery status
curl http://localhost:5000/api/integrations/system/aderm/reconciliation?hours=24 \
  -H "Authorization: Bearer <jwt-token>"
```

### 6. Verify Dead-Letter Queue

```bash
# List dead-letter entries
curl http://localhost:5000/api/integrations/system/aderm/reconciliation/dead-letter \
  -H "Authorization: Bearer <jwt-token>"
```

---

## Troubleshooting

### "AURA_API_TOKEN not configured"
- Set `AURA_API_TOKEN` environment variable

### "AURA_ANALYSIS_WEBHOOK_SECRET not configured"
- Set `AURA_ANALYSIS_WEBHOOK_SECRET` environment variable

### Webhook signature verification failed
- Ensure the secret matches what AURA is using
- Check clock sync - timestamps must be within 5 minutes

### Documents not being submitted to AI
- Check `AURA_AI_ANALYSIS_ENABLED=true`
- Verify `AURA_BASE_URL` is reachable from ADERM container

### SSO login not redirecting to AURA
- Ensure `NODE_ENV=production` (SSO bypass only works in dev)
- Check `AURA_BASE_URL` is correct

---

## Security Considerations

1. **Never commit secrets** - Use environment variables, not `.env` files in git
2. **Rotate secrets periodically** - Especially `SESSION_SECRET` and AURA tokens
3. **Use HTTPS in production** - Backend refuses to start with HTTP in production
4. **Webhook replay protection** - Timestamps older than 5 minutes are rejected
5. **Air-gapped**: Use internal DNS/hosts instead of public URLs

---

## Contact

For AURA-specific questions (SSO flow details, webhook format, API specs), contact the AURA team directly as they own that integration.