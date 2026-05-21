# AURA Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              CLIENT (React)                                 │
│                    https://aura.ecobank.com (IIS/Nginx)                     │
└─────────────────────────────────────┬───────────────────────────────────────┘
                                      │ HTTPS
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BACKEND (Flask + Gunicorn)                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │  Auth API   │  │  Audit API  │  │ Findings API│  │  Reports API        │ │
│  │  /api/v1/   │  │  /api/v1/   │  │  /api/v1/   │  │  /api/v1/           │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────────────┐ │
│  │  Forms API  │  │ Evidence API│  │ Chat/RAG API│  │  System API         │ │
│  │  /api/v1/   │  │  /api/v1/   │  │  /api/v1/   │  │  /api/v1/           │ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────────────┘ │
└─────────────────────────────────────┬───────────────────────────────────────┘
                                      │
          ┌───────────────────────────┼───────────────────────────┐
          ▼                           ▼                           ▼
┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐
│   PostgreSQL     │    │     Redis        │    │     Celery       │
│   (Primary DB)   │    │  (Cache/Queue)   │    │   (Workers)      │
│   Port: 5432     │    │  Port: 6379      │    │                  │
└──────────────────┘    └──────────────────┘    └──────────────────┘
                                              │
                                              ▼
                                    ┌──────────────────┐
                                    │  Ollama (LLM)    │
                                    │  Local Models    │
                                    │  Port: 11434     │
                                    └──────────────────┘
                                              │
                                              ▼
                                    ┌──────────────────┐
                                    │  ChromaDB        │
                                    │  (Vector Store)  │
                                    │  Port: 8000      │
                                    └──────────────────┘
```

## Component Responsibilities

### Flask Backend
- **API Layer**: 20+ blueprints (auth, audits, findings, evidence, reports, forms, chat, etc.)
- **Auth**: JWT tokens with role-based access control (RBAC)
- **Database**: SQLAlchemy ORM with PostgreSQL
- **Cache**: Redis for sessions and caching

### Celery Workers
- Async task processing (document parsing, webhook retries, deadline reminders)
- Scheduled jobs (nightly cleanup, periodic reconciliation)
- Queue routing: `heavy` (LLM tasks), `default` (all others)

### AI Services
- **Ollama**: Local LLM for document analysis, report generation, chat
- **ChromaDB**: Vector store for RAG (chat context, finding embeddings)
- **Circuit Breaker**: Prevents cascade failures when Ollama is down

### External Integrations
- **ADERM**: Document request management
- **Forma**: PDF/Word form processing
- **eCAP**: Audit planning data sync
- **PreRAT**: Risk assessment tool

## Data Flow Examples

### 1. Audit Creation
```
POST /api/v1/audits → Validate → DB insert → Celery: seed_default_permissions()
                                          → Return audit ID
```

### 2. Document Processing
```
POST /api/v1/forma/upload → Save to DB → Celery: parse_aderm_document
                                      → Ollama: extract fields
                                      → Update DB with parsed data
```

### 3. Chat with RAG
```
POST /api/v1/chat/query → Embed query → ChromaDB: similarity search
                              → Context + query → Ollama: generate response
                              → Return answer
```

## Security Layers

1. **Network**: VPN-only access, IIS reverse proxy
2. **Auth**: JWT with 1-hour expiry, refresh tokens
3. **RBAC**: 4 roles (super_admin, audit_head, auditor, readonly)
4. **Audit**: Every API call logged to `audit_access_logs` table

## Deployment

- **Backend**: Gunicorn with 4 workers + 1 master
- **Frontend**: React build served via IIS/Nginx
- **Workers**: 2 Celery processes (concurrency=2 each)
- **Health**: `/health` endpoint checks DB, Redis, Ollama

## Scaling Considerations

- **Read Replicas**: Not yet implemented (future: pgpool-II)
- **CDN**: Not yet implemented (future: Cloudflare/S3 for static files)
- **Session Store**: Currently cookie-based; Redis sessions planned