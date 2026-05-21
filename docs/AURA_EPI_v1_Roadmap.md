# AURA v1: EPI Pilot — The Foundation

**Project:** eProcess International (EPI) Integration
**Scope:** Ecobank Group IT Operations Subsidiary — Centralized Middle & Back-Office
**Deployment Model:** Controlled Single-Tenant Monolith
**Target Environment:** EPI Data Centre / Hostinger VPS Enterprise (air-gapped capable)
**Status:** Ready for Stabilization Sprint

---

## What EPI Is and Why It's the Right V1 Target

EPI (eProcess International) is Ecobank's centralized IT operations engine. It handles:
- Technology infrastructure management across the Group
- Systems management and operational support
- Middle and back-office function centralization
- The shared services layer that all 47 affiliates ultimately depend on

**Why this is the perfect V1 scope:** EPI is a single legal entity, single jurisdiction, single infrastructure. No cross-border data, no multi-currency regulatory complexity, no affiliate isolation requirements. We can deploy AURA as a functional, battle-tested monolith and prove the core audit engine works before introducing distributed complexity.

---

## V1 Architecture: The Controlled Monolith

```
[EPI Internal Users]
        |
   [Nginx Reverse Proxy]
        |
   [Flask + Waitress / Gunicorn]
        |
   [AURA Backend API]
   /         \
[PostgreSQL]  [ChromaDB Local]
              [Ollama - Local GPU Server]
```

**Key principle:** One server, one database, one vector store. No cross-affiliate routing. All complexity is functional, not distributed.

---

## The Lead Dev Priority List for V1

### Sprint 1 — Stabilization (Must complete before go-live)

#### 1. Fix Authentication — Real AD Integration
The auth endpoint currently hardcodes `MockADService` regardless of environment config. Before EPI deployment:
- Wire `USE_MOCK_AUTH` env flag to actually switch between `MockADService` and `LDAPAuthService`
- EPI LDAP/AD server: `ldap://ecobank-dc.internal` (already in `.env`)
- Implement JWT token blacklist using Redis (or a `revoked_tokens` DB table as V1 fallback)
- Add rate limiting on `/api/auth/login` (Flask-Limiter: 10 attempts / 15 minutes per IP)

#### 2. Add Alembic Database Migrations
Replace `init_db.py`'s `db.create_all()` with proper Alembic:
```bash
pip install alembic
alembic init migrations
# Generate first migration from current models
alembic revision --autogenerate -m "initial_schema"
```
This is non-negotiable before any production data touches the system.

#### 3. Move AI Workflows Off the Request Thread
The 5-minute LLM timeout inside sync Gunicorn workers will kill the system under any real load. For V1 EPI:
- Install Celery + Redis: `pip install celery redis`
- Wrap all `execute_workflow()` calls in a Celery task
- Return a `task_id` immediately; frontend polls `/api/tasks/{task_id}/status`
- This also gives EPI users visible progress on long-running audit workflows

#### 4. Environment Hardening
- Generate real `SECRET_KEY` and `JWT_SECRET_KEY` (minimum 64-char random hex)
- Set `FLASK_ENV=production`
- Validate all external service URLs (ADERM, PreRat, ARat, Forma) point to EPI internal endpoints, not `localhost`
- Ensure `CORS_ORIGINS` lists only EPI internal hostnames

#### 5. Basic Observability (EPI Ops team requirement)
- Configure Python logging to write structured JSON to files in `/var/log/aura/`
- Ensure `AuditAccessLog` table is monitored — this is EPI's audit trail
- Set up log rotation (logrotate or equivalent)

---

### Sprint 2 — EPI-Specific AI Workflows

#### Middle-Office Automation Hooks
Deploy custom AI workflow hooks for EPI's specific back-office operations:

| EPI Function | AURA Workflow | Agent Chain |
|---|---|---|
| Infrastructure audit | `WF-CONFIG-DRIFT-001` | AnomalyDetector → RiskAssessor → ReportGenerator |
| Access rights review | `WF-AUDIT-ISO27001-001` | ComplianceAuditor → EvidenceAnalyzer → RiskAssessor → ReportGenerator |
| Security log analysis | `WF-SOC-ANALYSIS-001` | AnomalyDetector → ComplianceAuditor → ReportGenerator |
| Document ingestion | `WF-DOC-INGEST-001` | DocumentProcessor × 3 |

#### EPI-Specific Document Types to Ingest
Priority ingestion set for EPI's RAG knowledge base:
1. Ecobank Group IT Security Policy
2. EPI Change Management Procedures
3. Data Centre Operations Manual
4. Business Continuity / DR Plans
5. Previous internal audit findings (ECAP format)
6. SWIFT CSP attestation documents
7. ISO 27001 Statement of Applicability

---

### Sprint 3 — Stability and Handoff

#### Performance Baseline
- Load test with EPI's expected concurrent user count (estimated: 15–30 internal audit staff)
- Confirm Qwen 14b model throughput on EPI's GPU server
- Set appropriate Gunicorn worker count for EPI's server spec

#### Backup and Recovery
- PostgreSQL: daily pg_dump to secure storage, 30-day retention
- ChromaDB: daily backup of `./chroma_db` directory
- Test restore procedure before go-live

#### User Acceptance Testing (UAT)
- EPI Audit Lead: end-to-end ISO 27001 workflow test
- EPI IT Security: SOC log analysis workflow test
- EPI Ops: document ingestion for 20 real EPI policy documents
- Sign-off from EPI Management before production declaration

---

## Out of Scope for V1

The following will **not** be built for V1 EPI. These are V2 items:

| Feature | Reason Deferred |
|---|---|
| Cross-affiliate data routing | No other affiliates in scope |
| Multi-tenant schema (affiliate_id) | Single tenant — not needed yet |
| Per-country regulatory sharding | Only Togolese/Group law applies to EPI |
| Multi-currency compliance logic | EPI handles internal IT, not retail banking |
| Geo-replicated database | Single data centre for V1 |
| Distributed Ollama topology | Single GPU server for V1 |
| Confidence scoring / hallucination guard | V2 AI quality feature |
| Semantic intent router | V2 AI quality feature |

---

## V1 Success Criteria

| Metric | Target |
|---|---|
| System uptime | 99.9% (planned maintenance windows excepted) |
| Authentication | Real AD login working for all EPI audit staff |
| Workflow completion rate | >95% of initiated audit workflows complete successfully |
| Document ingestion | 100 EPI documents ingested and retrievable via RAG |
| Report generation | ISO 27001 and SOC reports generated without manual intervention |
| Audit trail | 100% of user actions logged in `AuditAccessLog` |
| Confidence | None | Per-output confidence scoring |
| Observability | File logging | OpenTelemetry + Grafana + Loki |
| LLM routing | Keyword classifier | Trained intent classifier |
| Agent memory | None | PostgreSQL `agent_memory` table per audit |



---

## V1 Stack Lock (Do Not Change During V1)

| Component | Version | Notes |
|---|---|---|
| Python | 3.11 | Match EPI's server Python |
| Flask | 3.0.0 | Stable |
| PostgreSQL | 15.x | EPI's approved DB version |
| Qwen 2.5 | 14b (balanced) | Default model for EPI workloads |
| ChromaDB | 0.4.22 | Local persistence |
| Gunicorn | Latest stable | With Celery workers added |
| Redis | 7.x | Celery broker for async tasks |
