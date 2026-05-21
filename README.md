# AURA — Autonomous Audit Intelligence Platform

**AURA** is an AI-powered internal audit management platform built for Ecobank's Internal Audit Division. It runs fully **air-gapped** — all LLM inference happens locally via [Ollama](https://ollama.com), with no data leaving the corporate network.

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [AI Agents](#ai-agents)
- [Features](#features)
- [Getting Started](#getting-started)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [User Roles](#user-roles)
- [Development](#development)

---

## Overview

AURA automates the most time-consuming parts of internal auditing:

- Multi-agent AI workflows for compliance checks (ISO 27001, PCI-DSS, SWIFT CSP)
- RAG-powered document search and Q&A across your entire audit corpus
- Real-time risk scoring and anomaly detection
- Automated report generation (PDF / Word)
- Full audit lifecycle management: planning → fieldwork → reporting → completion

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        AURA Frontend                        │
│              React 18 + TypeScript + Tailwind v4            │
└────────────────────────┬────────────────────────────────────┘
                         │ REST + SSE + WebSocket
┌────────────────────────▼────────────────────────────────────┐
│                     Flask 3.0 Backend                       │
│   Blueprints: auth · audits · reports · chat · system       │
│               findings · workflows · users                  │
├─────────────────────────────────────────────────────────────┤
│  Celery Workers (Redis broker)  │  Flask-SocketIO           │
│  - run_workflow_task            │  Namespace: /aura         │
│  - send_deadline_reminders      │  Push: workflow_complete  │
├─────────────────────────────────────────────────────────────┤
│  PostgreSQL (audit data)  │  ChromaDB (vector embeddings)   │
└─────────────────────────────────────────────────────────────┘
                         │
┌────────────────────────▼────────────────────────────────────┐
│                    Ollama (local LLM)                       │
│  qwen2.5:7b-instruct   — routing / planning (Workflow Bot)  │
│  qwen2.5:14b-instruct  — document analysis / evidence       │
│  qwen2.5:32b-instruct  — compliance / risk / reporting      │
└─────────────────────────────────────────────────────────────┘
```

### 3-Tier Model Strategy

| Tier | Model | Used by |
|------|-------|---------|
| Fast (routing) | `qwen2.5:7b-instruct` | Workflow Bot planning, document classification |
| Analyst | `qwen2.5:14b-instruct` | Document processor, anomaly detector, evidence analyzer |
| Brain | `qwen2.5:32b-instruct` | Compliance auditor, risk assessor, report generator |

Override any tier via env vars: `AGENT_MODEL_FAST`, `AGENT_MODEL_ANALYST`, `AGENT_MODEL_BRAIN`.

---

## Tech Stack

**Frontend**
- React 18 + TypeScript
- Tailwind CSS v4 with glassmorphism design
- shadcn/ui component library
- Recharts for visualisations
- Socket.IO client for real-time push
- Vite 6 build system

**Backend**
- Flask 3.0 (Blueprint architecture)
- SQLAlchemy 2.0 + PostgreSQL
- Flask-Migrate (Alembic)
- Celery 5 + Redis (async task queue)
- Flask-SocketIO + eventlet (WebSocket push)
- Flask-JWT-Extended + PyJWT (stateless auth with JTI revocation)
- Flask-Limiter (rate limiting)
- Flask-Mail (email notifications)
- `ldap3` (Active Directory / LDAP authentication)
- `pyotp` + `qrcode` (TOTP two-factor authentication)
- `bcrypt` (password hashing)

**AI / ML**
- Ollama (local LLM inference, air-gapped)
- ChromaDB (vector embeddings / RAG)
- `httpx` (async Ollama API calls)
- RAG pipeline: chunking → embedding → retrieval → synthesis

---

## AI Agents

Six specialised agents orchestrated by the **AgentOrchestrator**:

| Agent | Model Tier | Capabilities |
|-------|-----------|-------------|
| **Document Processor** | Analyst (14b) | Quality check, classify, extract metadata, chunk |
| **Evidence Analyzer** | Analyst (14b) | Validate evidence, assess sufficiency |
| **Anomaly Detector** | Analyst (14b) | Transaction anomalies, security log analysis, config drift |
| **Compliance Auditor** | Brain (32b) | ISO 27001, PCI-DSS, SWIFT CSP, GDPR assessments |
| **Risk Assessor** | Brain (32b) | Risk scoring, gap analysis, risk register |
| **Report Generator** | Brain (32b) | Executive briefs, conformity reports, ROC generation |

### Workflow Execution Modes

1. **Template fast-path** — pre-defined workflows (e.g. `WF-AUDIT-ISO27001-001`) run without LLM planning
2. **LLM-powered planning** — pass `workflow_type: "auto"` with a `task_description`; the Workflow Bot (7b) generates a dynamic execution plan at runtime

Available templates:
- `WF-DOC-INGEST-001` — document ingestion pipeline
- `WF-AUDIT-ISO27001-001` — ISO 27001 full assessment
- `WF-AUDIT-PCI-DSS-001` — PCI-DSS assessment + ROC
- `WF-RISK-ASSESSMENT-001` — gap risk assessment + register
- `WF-FRAUD-ANOMALY-001` — fraud and anomaly detection
- `WF-SOC-ANALYSIS-001` — SOC security log analysis
- `WF-CONFIG-DRIFT-001` — configuration drift detection

---

## Features

### Audit Management
- Full audit lifecycle: Planning → Fieldwork → Reporting → Completed
- 21 Ecobank-specific audit categories (extensible via DB)
- Gantt / timeline view with today-line and status filters
- Audit comparison — side-by-side delta (findings, progress, duration)
- Risk level tracking: Low / Medium / High / Critical

### AI Chat & Search
- Streaming AI chat (SSE token-by-token) with full audit context
- **Natural language search** — "Find all high-risk access control findings from 2024"
- RAG synthesis: vector retrieval + LLM answer with source citations
- Search history and suggested queries
- Filters: type (audit/finding/document), collection, severity

### Findings Tracker
- Full Finding lifecycle with severity, status, owner, remediation deadline
- Critical/High/Medium/Low severity tiers
- Open / In Progress / Closed / Risk Accepted statuses

### Compliance & Reporting
- Compliance score dashboard per framework (ISO 27001, PCI-DSS, SWIFT CSP)
- PDF and Word report export
- Report approval workflow: Draft → Submitted → Approved / Rejected

### Security
- JWT authentication with JTI blacklist (server-side revocation on logout)
- Active Directory / LDAP SSO (on-premises, works air-gapped)
- **TOTP two-factor authentication** with backup codes
- Password change with bcrypt verification and strength meter
- Rate limiting on auth endpoints (Flask-Limiter)
- Role-based access control (Auditor / Audit Head / Super Admin)

### Real-time
- WebSocket push notifications (workflow complete, findings, deadlines)
- SSE token streaming for AI chat responses
- Live activity feed from audit access logs

### Email Notifications (Flask-Mail)
- Audit assignment notification
- Deadline reminders (7 days and 3 days, Celery beat)
- Workflow completion / failure alerts

### Dark Mode
- System-preference detection on first visit
- Manual toggle (persisted to localStorage)
- Full dark mode CSS overrides for all components

---

## Getting Started

### Prerequisites

- Python 3.11+
- Node.js 20+ / pnpm
- PostgreSQL 15+
- Redis 7+
- [Ollama](https://ollama.com) with models pulled:
  ```bash
  ollama pull qwen2.5:7b-instruct
  ollama pull qwen2.5:14b-instruct
  ollama pull qwen2.5:32b-instruct
  ```
- ChromaDB (runs as a service or embedded)

### Backend Setup

```bash
cd backend
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env       # edit with your values

# Database setup
flask db upgrade
flask seed-db

# Start Flask dev server
flask run --port 5000

# Start Celery worker (separate terminal)
celery -A src.app:celery_app worker -Q heavy,default -c 2 --loglevel=info

# Start Celery beat scheduler (separate terminal)
celery -A src.app:celery_app beat --loglevel=info
```

### Frontend Setup

```bash
# From project root
pnpm install
pnpm dev
```

The app runs at `http://localhost:5173`.

### Docker (recommended for production)

```bash
docker-compose up -d
```

---

## Environment Variables

```env
# Flask
FLASK_ENV=production
SECRET_KEY=<random-secret>
JWT_SECRET_KEY=<random-secret>

# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/aura

# Redis / Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# Ollama
OLLAMA_API_URL=http://localhost:11434
OLLAMA_TIMEOUT=600           # seconds per LLM call (default auto-scales by model tier)
AGENT_MODEL_FAST=qwen2.5:7b-instruct
AGENT_MODEL_ANALYST=qwen2.5:14b-instruct
AGENT_MODEL_BRAIN=qwen2.5:32b-instruct

# ChromaDB
VECTOR_DB_URL=http://localhost:8000

# Active Directory (production)
USE_MOCK_AUTH=false
AD_SERVER=ldap://dc01.ecobank.com
AD_BASE_DN=DC=ecobank,DC=com
AD_USE_SSL=true
AD_SERVICE_ACCOUNT=svc_aura@ecobank.com
AD_SERVICE_PASSWORD=<service-account-password>

# Email (Flask-Mail)
MAIL_SERVER=smtp.ecobank.com
MAIL_PORT=587
MAIL_USE_TLS=true
MAIL_USERNAME=aura@ecobank.com
MAIL_PASSWORD=<mail-password>
MAIL_DEFAULT_SENDER=AURA Platform <aura@ecobank.com>

# Admin seed
ADMIN_EMAIL=admin@ecobank.com
ADMIN_PASSWORD=<strong-password>

# CORS
CORS_ORIGINS=https://aura.ecobank.com
```

---

## API Reference

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | Login (supports `totp_code` for 2FA) |
| GET | `/api/auth/verify` | Verify JWT token |
| POST | `/api/auth/logout` | Logout (revokes token) |
| GET/PUT | `/api/auth/me` | Get / update profile |
| POST | `/api/auth/change-password` | Change password |
| POST | `/api/auth/2fa/setup` | Generate TOTP QR code |
| POST | `/api/auth/2fa/verify-setup` | Activate 2FA + get backup codes |
| POST | `/api/auth/2fa/disable` | Disable 2FA |
| POST | `/api/auth/2fa/backup-codes` | Regenerate backup codes |

### Audits
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/audits` | List audits (role-scoped) |
| POST | `/api/audits` | Create audit |
| GET | `/api/audits/<id>` | Get audit detail |
| PUT | `/api/audits/<id>` | Update audit |
| GET | `/api/audits/types` | List audit categories |
| GET | `/api/audits/compare?a=<id>&b=<id>` | Compare two audits |

### AI / Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat/` | Chat (streaming SSE or blocking) |
| POST | `/api/chat/query` | RAG query with LLM synthesis |
| GET | `/api/chat/search?q=<query>` | Semantic search (no LLM) |
| POST | `/api/chat/ingest` | Ingest document into RAG |
| GET | `/api/chat/collections` | List ChromaDB collections |

### Workflows
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/workflows/run` | Start async workflow |
| GET | `/api/workflows/status/<task_id>` | Poll task status |
| GET | `/api/workflows/templates` | List available templates |

### WebSocket (Socket.IO)
- **Namespace:** `/aura`
- **Connect:** `?token=<jwt>`
- **Rooms:** `user_<id>` (personal), `role_<role>` (role-wide)
- **Events emitted by server:**
  - `workflow_complete` — `{ workflow_type, audit_id, success, completed_at }`

---

## User Roles

| Role | Access |
|------|--------|
| **Auditor** | Own assigned audits, chat, search, findings, reports |
| **Audit Head** | All audits in their department, audit comparison, team view |
| **Super Admin** | Full access: system health, user management, agent config, audit categories |

---

## Development

### Project Structure

```
AURA-UI/
├── backend/
│   └── src/
│       ├── agents/          # AI agents (base, orchestrator, 6 specialised)
│       ├── api/             # Flask blueprints
│       ├── config/          # Environment configs
│       ├── middleware/       # Auth decorators
│       ├── models/          # SQLAlchemy models
│       ├── services/        # AD auth, email, export, ARat
│       ├── tasks/           # Celery tasks (workflows, deadlines)
│       ├── constants.py     # Enums: UserRole, AuditStatus, FindingSeverity…
│       ├── extensions.py    # Shared Flask extensions (Celery, Limiter, SocketIO)
│       └── app.py           # Application factory
├── src/
│   ├── app/
│   │   ├── components/dashboard/   # All dashboard UI components
│   │   └── pages/                  # Login, HR Audits, Finance Audits, Settings
│   ├── contexts/            # React contexts: Auth, Theme, Socket
│   ├── services/            # API service layer (auth, audits, AI, findings…)
│   ├── styles/              # theme.css (Tailwind + dark mode overrides)
│   └── types/               # TypeScript interfaces
└── docs/                    # Product vision and roadmap documents
```

### Development Credentials (Mock Auth)

Set `USE_MOCK_AUTH=true` (default in dev). Quick-login users available on the login page:

| Username | Role |
|----------|------|
| `michael.yorke` | Auditor |
| `madi.emmanuel` | Auditor |
| `ghana.kwame` | Audit Head |
| `samuel.acheampong` | Super Admin |

All passwords: `dev123`

---

## Roadmap

See [docs/AURA_EPI_v1_Roadmap.md](docs/AURA_EPI_v1_Roadmap.md) for the EPI v1 delivery plan and [docs/AURA_Global_v2_Vision.md](docs/AURA_Global_v2_Vision.md) for the broader Ecobank Group v2 vision.

---

*Built for Ecobank Internal Audit Division · Air-Gapped Infrastructure · Powered by Local LLMs*
