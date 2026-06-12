# AURA Architecture & Security Profile

Document owner: Internal Audit Technology / AURA Engineering  
Environment: UAT production-simulation deployment  
Last updated: 2026-05-27  
Classification: Internal / Confidential

## 1. System Overview & Model Inventory

AURA is a self-hosted internal audit platform for Ecobank audit workflows. It provides audit planning, document ingestion, evidence handling, RAG-assisted audit querying, agent-assisted analysis, meeting transcription, approvals, reporting, and satellite application integrations for ADERM, PreRat, ARat, and Forma.

The platform is designed for an air-gapped or tightly controlled internal bank network. It does not require public internet access during normal operation.

### AI Model Inventory

The primary local language model used by AURA UAT is:

| Model role | Model | Runtime | Hosting |
| --- | --- | --- | --- |
| Fast agent / general LLM tasks | `qwen2.5:7b-instruct` | Ollama | Self-hosted RHEL server |
| Optional higher-capacity reasoning model | `qwen2.5:14b` | Ollama | Self-hosted RHEL server |

The application communicates with Ollama through the internal Ollama API endpoint configured as:

```text
OLLAMA_API_URL=http://localhost:11434
```

In containerized deployment, application containers may resolve the host Ollama service through:

```text
http://host.docker.internal:11434
```

### Source & Delivery of Model Weights

Because the AURA environment is intended to run without public internet access, model binaries and weights are not pulled live from the internet inside the UAT environment. They are transferred into the controlled environment through approved internal staging, such as a secure bastion host, scanned removable storage, or an approved artifact transfer process.

Before loading into Ollama, model artifacts should be checked according to Ecobank internal software intake controls, including malware scanning, checksum validation where available, and approval by the infrastructure/security team.

### Hosting Location

AURA is deployed on Red Hat Enterprise Linux using Docker-compatible container infrastructure.

Controlled deployment fields to confirm before final sign-off:

| Field | Value |
| --- | --- |
| RHEL server hostname | `[CONFIRM_HOSTNAME]` |
| Server IP / internal DNS | `[CONFIRM_INTERNAL_ADDRESS]` |
| Container runtime | Docker / Podman-compatible runtime |
| Primary application image | `aura-backend:uat` |
| Frontend image | `aura-frontend:uat` |
| Database | PostgreSQL |
| Cache / task broker | Redis |
| Vector/RAG persistence | Local Chroma persistence volume |
| LLM runtime | Ollama on the internal host |

## 2. Network Profile & Hardening

### Inbound Network Profile

AURA is intended to be accessed only from the Ecobank internal network or approved VPN routes. Public internet exposure is not required.

Expected inbound access:

| Port | Purpose | Exposure |
| --- | --- | --- |
| 80 | HTTP entrypoint / redirect to HTTPS, if enabled | Internal network only |
| 443 | HTTPS UI/API entrypoint | Internal network only |
| 3001 | Grafana monitoring console, if enabled | Localhost-bound or restricted admin access only |

The production compose profile places the backend and optional satellite containers on the internal Docker network using `expose`, not public host port mappings. Nginx is the intended public entrypoint for the UI and API.

Internal-only service ports include:

| Service | Internal port |
| --- | --- |
| AURA Backend | 5000 |
| ADERM optional satellite container | 8001 |
| PreRat optional satellite container | 8002 |
| Forma optional satellite container | 8003 |
| ARat optional satellite container | 8004 |
| PostgreSQL | 5432 |
| Redis | 6379 |
| Ollama | 11434 |

### Outbound Network Profile

Normal production operation requires no outbound internet access.

```text
Outbound internet access: None / All outbound internet blocked.
```

Any exception for package installation, model intake, system patching, vulnerability updates, or artifact movement must occur through Ecobank-approved infrastructure procedures outside the live application runtime.

### Isolation Controls

The air-gapped architecture structurally prevents unapproved outbound telemetry, package updates, crash reporting, and analytics callbacks.

The following controls apply:

- Ollama runs locally and serves models over the internal host interface.
- Python/Flask services run inside controlled containers and do not require external telemetry.
- Docker containers are expected to run without internet egress in the UAT environment.
- Sentry/external crash reporting is disabled unless an internal DSN is explicitly approved.
- Frontend analytics and third-party browser telemetry are not required for normal operation.
- Dependency updates and model updates are performed through controlled offline artifact promotion.

## 3. Data Governance & Privacy Affirmation

AURA processes audit data entirely within the Ecobank-controlled environment.

### Data Boundary Statement

100% of prompts, uploaded audit documents, RAG pipeline artifacts, extracted text, embeddings, metadata, logs, workflow records, approvals, and model outputs are processed and stored locally within the Ecobank network.

No audit prompt, audit document, vector embedding, model response, user metadata, or operational log is sent to an external cloud LLM provider or public internet service during normal operation.

### Local Data Stores

| Data type | Storage location |
| --- | --- |
| Users, roles, audits, findings, approvals, metadata | Self-hosted PostgreSQL |
| RAG/vector artifacts | Local Chroma persistence volume |
| Uploaded files and generated artifacts | Controlled server/container filesystem volumes |
| Background job state | Redis / Celery runtime |
| Application and container logs | Local host/container logging stack |
| Model weights | Local Ollama model store on the RHEL server |

### Document Ingestion and RAG Boundary

Uploaded audit documents are ingested by local backend services. Text extraction, chunking, indexing, retrieval, and LLM query generation occur within the self-hosted environment. Retrieved context is sent only to the local Ollama model endpoint.

## 4. Access Control & Authentication

### Authentication Layer

AURA supports a secure internal authentication model suitable for UAT and controlled production simulation. The deployment configuration supports local authentication and can be aligned with enterprise identity controls depending on the target environment.

Current UAT-oriented configuration:

```text
USE_LOCAL_AUTH=true
USE_MOCK_AUTH=false
```

Administrative credentials and secrets must be generated uniquely for the UAT environment and must not be reused from local development.

### Role-Based Access Control

AURA enforces role-based access control across backend API routes and audit resources.

Primary user roles:

| Role | Typical access |
| --- | --- |
| `auditor` | Access to audits assigned to or created by the user |
| `audit_head` | Access to audits within the user department |
| `super_admin` | Administrative access across the platform |

Access checks are enforced at the API/resource layer using localized database permissions. Sensitive audit resources, evidence, workflows, document requests, meetings, learning records, and ADERM document operations are expected to validate both role and resource ownership or department boundary before returning data or performing state changes.

### Security Enforcement Notes

The platform includes controls for:

- Authentication guard checks on protected API routes.
- Department-level audit access for audit heads.
- Assigned-user access for auditors.
- Super-admin-only administrative functions.
- Protection against path traversal in upload flows.
- SSRF controls around document, evidence, and transcription pipelines.
- Validation of unsafe request parameters such as similarity thresholds and collection names.

## 5. Operations: Logging, Encryption & Monitoring

### Logs & Audit Trails

AURA records operational and security-relevant events for internal audit review.

Logging sources include:

- Flask backend application logs.
- Celery worker and scheduled task logs.
- Container runtime logs.
- Audit access logs for sensitive API and database actions.
- Integration/service activity logs for satellite applications.
- Authentication and authorization event logs.

Logs are intended to include a `correlation_id` or equivalent request identifier so that user activity, API calls, background tasks, and downstream operations can be traced during investigation.

Sensitive fields must be redacted from logs, including passwords, tokens, refresh tokens, authorization headers, secrets, and high-risk document content.

### Encryption In Transit

External browser-to-application traffic should terminate over TLS at the internal Nginx reverse proxy.

Internal database connections are configured for PostgreSQL TLS support in the production compose profile using SSL-enabled PostgreSQL startup settings and `sslmode=require` in the database URL.

### Encryption At Rest

Data at rest is protected through standard server-side storage controls. The deployment should use Ecobank-approved disk or volume encryption for:

- PostgreSQL data volume.
- Redis persistence volume, if persistence is enabled.
- Uploaded document storage.
- Chroma/vector persistence.
- Model artifact storage.
- Backup locations.

Database backups, Chroma backups, and exported audit artifacts should inherit the same encryption and retention controls as production-sensitive internal audit data.

### Monitoring

The container stack includes Prometheus and Grafana components for operational monitoring.

Expected monitoring areas:

- Backend health.
- Redis health.
- Celery worker health.
- API latency and error rates.
- Container uptime and restart frequency.
- Disk/storage pressure.
- Background job failures.
- Integration failures for ADERM, PreRat, ARat, and Forma.

Grafana access must be restricted to approved administrators. In the hardened compose profile, Grafana is bound to localhost by default and should be accessed through an approved administrative path such as SSH tunneling or internal reverse proxy controls.

## 6. Vulnerability Management

AURA is containerized for repeatable deployment on Red Hat Enterprise Linux. The runtime uses hardened base images and controlled service images for backend, frontend, database, Redis, Nginx, Prometheus, Grafana, Celery workers, and optional satellite applications.

### Container and Dependency Controls

Before deployment to UAT or production-simulation use, the following controls should be completed:

- Build images from approved source repositories.
- Use pinned or reviewed base images.
- Scan container images with Ecobank-approved vulnerability tooling.
- Review Python, Node, and OS package vulnerabilities.
- Reject images with unresolved critical vulnerabilities unless formally risk-accepted.
- Store built images in an approved internal registry or controlled artifact location.
- Deploy only signed or approved artifacts where the platform supports it.

### Secure Development Review

The AURA codebase has undergone senior engineering review focused on production readiness, including:

- SSRF exposure in document and transcription pipelines.
- Audit ownership and department authorization boundaries.
- Workflow ownership checks.
- Health endpoint exposure.
- TOTP validation behavior.
- Role enum consistency across integrations.
- Raw exception handling and error response hygiene.
- Upload path traversal protection.
- API regression coverage for core security paths.

### Current Readiness Statement

AURA is suitable for controlled UAT production-simulation testing only after the following environment-specific items are confirmed:

- Exact RHEL hostname and internal DNS/IP are documented.
- UAT secrets are generated and stored in approved secret-management procedures.
- TLS certificate strategy is approved.
- Container vulnerability scans are completed.
- Outbound network blocking is verified by infrastructure/security.
- Backup and restore procedures are tested.
- Monitoring access is restricted to approved administrators.
- Final regression tests are executed inside the clean Docker test environment.

Until these controls are confirmed, AURA should not be treated as fully approved for live banking production workloads.

