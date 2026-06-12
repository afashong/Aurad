# AURA Production Readiness Fixes

Status date: 2026-05-28

This note supersedes older stabilization notes that still describe previously
fixed issues as open.

## Fixed In The Current UAT Build

- Authentication service selection is environment-driven.
- Production startup rejects mock authentication.
- Access tokens are blacklist-aware.
- Refresh tokens are rejected on access-token paths.
- Login is rate-limited.
- Cookie-authenticated browser writes require a CSRF header.
- SSRF-sensitive document and transcription fetches validate HTTPS public URLs.
- Celery, Redis-backed workers, and scheduled tasks are included in the
  production-style Compose stack.
- Structured JSON logging is enabled outside debug mode.
- UAT Docker images and `AURA-uat ready.tar` have been rebuilt.

## Still Required On The UAT Server

- Rotate every placeholder secret before starting the stack.
- Confirm AD/LDAP or approved local UAT authentication settings.
- Run database migration and restore rehearsal.
- Run one end-to-end Celery workflow with Ollama.
- Confirm configured Qwen/Ollama model tiers are present.
- Complete the HTTPS/Nginx smoke test from the UAT network.
- Confirm host-satellite routing for ADERM, PreRat, ARat, and Forma.
