# Skills & Agents Studio

Complete reference for building, deploying, and managing AI agents in AURA.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Agent Concepts](#2-agent-concepts)
3. [Creating Agents](#3-creating-agents)
4. [Creating Skills](#4-creating-skills)
5. [Triggers](#5-triggers)
6. [Security](#6-security)
7. [API Reference](#7-api-reference)
8. [Troubleshooting](#8-troubleshooting)

---

## 1. Overview

### What is the Skills & Agents Studio?

The Skills & Agents Studio is the configuration layer that allows Super Admins to create, deploy, and manage AI agents inside AURA. Agents are autonomous components that analyse audit content — documents, evidence files, risk registers — and produce structured findings without requiring manual prompting from auditors.

Skills are the knowledge base agents draw on. A skill is a file (JSON or Markdown) that encodes a standard, procedure, or template. Agents reference skills by path; the loader caches them in memory so every agent request has instant access to the relevant knowledge.

### Why use it?

| Without the Studio | With the Studio |
|---|---|
| Auditors manually prompt the AI per document | Agents fire automatically on document upload |
| AI has no prior knowledge of your frameworks | Skills inject ISO 27001, COBIT, your own procedures directly into every request |
| Behaviour is inconsistent across users | Every agent has a fixed system prompt and validated configuration |
| No audit trail for AI actions | Every agent execution is logged to the audit access log |

### Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│  Frontend — Skills & Agents Studio (/studio)                    │
│                                                                 │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────┐   │
│  │ Active Agents│  │   Skills     │  │  Build / Upload      │   │
│  │  (list, view,│  │ (list, down- │  │  (visual builder or  │   │
│  │   configure) │  │  load, del.) │  │   raw YAML upload)   │   │
│  └──────────────┘  └──────────────┘  └──────────────────────┘   │
└────────────────────────────┬────────────────────────────────────┘
                             │ REST API  (/api/v1/agents, /api/v1/skills)
┌────────────────────────────▼────────────────────────────────────┐
│  Backend                                                        │
│                                                                 │
│  AgentLoader ─── validates & hot-reloads YAML from disk         │
│  AgentValidator ─ 3-layer validation (schema, security, rules)  │
│  AgentConfig ──── Pydantic model (type safety + constraints)    │ 
└────────────────────────────┬────────────────────────────────────┘
                             │
┌────────────────────────────▼────────────────────────────────────┐
│  Studio Volume  (/studio)                                       │
│                                                                 │
│  agents/                                                        │
│    core/        ← shipped with AURA, read-only                  │
│    custom/      ← user-uploaded agents, active                  │
│    disabled/    ← toggled-off agents (YAML preserved)           │
│  skills/                                                        │
│    frameworks/  ← JSON control frameworks                       │
│    procedures/  ← Markdown investigation procedures             │
│    templates/   ← JSON output templates                         │
└─────────────────────────────────────────────────────────────────┘
```

**Key behaviours:**

- Custom agents with the same `id` as a core agent take precedence, enabling safe overrides of built-in behaviour.
- Disabling an agent moves its YAML file to `disabled/`. Re-enabling restores it. The file is never deleted on toggle.
- Skills are loaded into memory at startup and on every hot-reload. Changes to skill files take effect on the next reload.

---

## 2. Agent Concepts

### What is an agent?

An agent is a YAML file that defines how the AI should behave for a specific audit task. It specifies:

- **What the AI knows** — which skills (frameworks, procedures, templates) to load into context
- **What the AI should do** — a system prompt that describes the task
- **When to activate** — trigger rules that match document types, audit types, or keywords
- **How to respond** — output format, confidence scores, model parameters

### How agents work

1. An auditor uploads a document to the Evidence Vault.
2. AURA reads the document's `document_type` and `audit_type` metadata.
3. `AgentLoader.find_agents_for_trigger()` matches those values against every active agent's trigger rules.
4. Each matching agent receives the document content plus its pre-loaded knowledge.
5. The LLM generates a structured response (findings, risk ratings, recommendations).
6. The response is stored and linked to the document in the audit record.

### Agent lifecycle

```
Upload YAML ──► Validate (3 layers) ──► Write to custom/ ──► Hot-reload into cache
                      │
                      └── Validation fails → 422 response with error list
                                             (YAML not written to disk)

Active ──► Toggle off ──► Move to disabled/ ──► Removed from cache
       ◄── Toggle on  ──── Move to custom/  ──── Re-parsed and cached
```

**Status values:**

| Status | Meaning |
|---|---|
| `active` | Loaded and matching triggers |
| `disabled` | File in `disabled/`, not loaded |
| `testing` | Loaded but excluded from automatic trigger matching |

---

## 3. Creating Agents

### Option A — Visual Builder

Navigate to `/studio` → **Build Agent**. The builder generates valid YAML from form inputs and calls the same upload endpoint as a raw YAML upload.

### Option B — Raw YAML Upload

Navigate to `/studio` → **Upload New** → **Upload Agent**. Drag and drop a `.yaml` or `.yml` file (max 1 MB).

### YAML Schema Reference

The YAML file must have an `agent:` root key. All fields below are direct children of that key.

```yaml
agent:
  # ── Identity ────────────────────────────────────────────
  id:          string   # required. Unique, alphanumeric + hyphens/underscores, 3–64 chars.
                        # Reserved: system, core, default, aura
  name:        string   # required. Human-readable, 3–128 chars.
  version:     string   # optional. Semantic version e.g. "1.2.0". Default: "1.0.0"
  author:      string   # optional. Max 128 chars.
  created:     date     # optional. ISO 8601 date e.g. "2024-06-01"
  description: string   # optional. Max 1000 chars.

  # ── Lifecycle ───────────────────────────────────────────
  status: active | disabled | testing   # Default: active

  # ── Behaviour ───────────────────────────────────────────
  triggers:              # optional list
    - type: document_type | audit_type | keyword
      value: [string, …]

  capabilities: [string, …]   # optional. Free-form skill tags.

  system_prompt: string  # required. Min 10 chars, max 5000 chars.

  tools: [string, …]     # optional. Must be from the approved list.

  knowledge: [string, …] # optional. Relative paths within skills/. Max 20 files.

  # ── Model ───────────────────────────────────────────────
  model:
    name:        string   # Ollama model identifier. Default: qwen2.5:7b-instruct
    temperature: float    # 0.0–2.0. Default: 0.3
    max_tokens:  integer  # 1–32768. Default: 2000
    top_p:       float    # 0.0–1.0. Default: 0.9

  # ── Output ──────────────────────────────────────────────
  output:
    format:             structured | markdown | plain   # Default: structured
    include_confidence: boolean   # Default: true
    include_sources:    boolean   # Default: true

  # ── Performance ─────────────────────────────────────────
  performance:
    max_concurrent_requests: integer   # 1–10. Default: 2
    timeout_seconds:         integer   # 10–600. Default: 120
    cache_results:           boolean   # Default: false
    cache_ttl_hours:         integer   # 1–168. Default: 24
```

### Field Descriptions

**`id`**
The unique machine identifier for the agent. Used in API paths and log references. Once deployed, changing the `id` creates a new agent rather than updating the existing one.

```yaml
id: "fraud-detection-001"   # good
id: "My Agent"              # rejected — spaces not allowed
id: "system"                # rejected — reserved word
```

**`triggers`**
Defines when the agent is automatically invoked. Each trigger has a `type` and one or more `value` strings. The agent fires if *any* trigger matches — the matching is case-insensitive.

```yaml
triggers:
  - type: "audit_type"
    value:
      - "it_audit"
      - "sox_itgc"
  - type: "keyword"
    value: "privileged access"   # bare string is accepted
```

**`system_prompt`**
The instruction injected at the start of every conversation. Be specific — describe what to look for, what to flag, and what output format is expected. The tone instruction from the Builder is appended after the user's prompt.

**`tools`**
A list of approved tool names the agent may call. Requesting an unknown tool causes upload to fail. See [Allowed Tools](#allowed-tools).

**`knowledge`**
Relative paths to skill files within the `skills/` directory. The path must match a file that already exists on the server.

```yaml
knowledge:
  - "frameworks/iso27001_controls.json"
  - "procedures/fraud_investigation.md"
```

**`model.name`**
Must follow the Ollama `family:tag` format and be in the approved model list. See [Allowed Models](#allowed-models).

### Full Example — Compliance Gap Detector

```yaml
agent:
  id: "compliance-gap-detector"
  name: "Compliance Gap Detector"
  version: "1.0.0"
  author: "Internal Audit Team"
  created: "2025-01-10"
  status: "active"
  description: >
    Analyses uploaded policy and procedure documents against ISO 27001:2022
    controls. Identifies gaps, non-conformities, and outdated provisions.

  triggers:
    - type: "document_type"
      value:
        - "policy"
        - "procedure"
    - type: "keyword"
      value:
        - "information security policy"
        - "access control policy"
        - "gap analysis"

  capabilities:
    - "policy_review"
    - "gap_analysis"
    - "iso27001_mapping"

  system_prompt: |
    You are a compliance specialist trained in ISO/IEC 27001:2022.

    When reviewing a document:
    1. Map each stated control or requirement to the relevant ISO 27001 Annex A control.
    2. Identify any gaps — controls required by the standard but absent from the document.
    3. Flag any provisions that conflict with or weaken standard requirements.
    4. Note any clauses that reference superseded versions of standards.

    Return a JSON object with this structure:
    {
      "document_summary": "string",
      "controls_mapped": [{"iso_ref": "A.x.x", "description": "string", "status": "compliant|partial|absent"}],
      "gaps": [{"iso_ref": "A.x.x", "description": "string", "severity": "high|medium|low"}],
      "conflicts": [{"clause": "string", "issue": "string"}],
      "overall_compliance_rating": "compliant|partially_compliant|non_compliant",
      "recommendations": ["string"]
    }

  tools:
    - "chromadb_search"
    - "compliance_checker"

  knowledge:
    - "frameworks/iso27001_controls.json"

  model:
    name: "qwen2.5:14b-instruct"
    temperature: 0.2
    max_tokens: 3000
    top_p: 0.9

  output:
    format: "structured"
    include_confidence: true
    include_sources: true

  performance:
    max_concurrent_requests: 2
    timeout_seconds: 180
    cache_results: false
```

### Minimal Example — Keyword-triggered summariser

```yaml
agent:
  id: "board-report-summariser"
  name: "Board Report Summariser"
  status: "active"
  system_prompt: |
    Summarise this board report in plain English. Extract: key decisions made,
    risk items escalated, action items with owners, and any audit-relevant
    disclosures. Return as structured JSON.

  triggers:
    - type: "keyword"
      value:
        - "board minutes"
        - "board report"
        - "committee report"

  model:
    name: "qwen2.5:7b-instruct"
    temperature: 0.4
    max_tokens: 1500
```

---

## 4. Creating Skills

Skills are static knowledge files stored in the studio volume. Agents reference them by relative path. The loader reads them once at startup and caches them in memory — changes require a reload (restart or `AgentLoader.reload_agents()`).

### Skill Types

| Type | Directory | Format | Purpose |
|---|---|---|---|
| `framework` | `skills/frameworks/` | JSON | Control standards and regulatory frameworks (ISO 27001, COBIT, IPPF) |
| `procedure` | `skills/procedures/` | Markdown | Step-by-step investigation and testing procedures |
| `template` | `skills/templates/` | JSON | Structured output templates agents use to format responses |

### File Formats

**Frameworks (JSON)**

Frameworks encode control standards in structured form so agents can reference specific controls, map audit findings to standard identifiers, and generate gap analyses.

Required top-level keys (by convention — the loader does not enforce schema beyond valid JSON):

```json
{
  "skill_id": "iso27001-controls-v2022",
  "name": "ISO 27001:2022 Information Security Controls",
  "version": "2.0",
  "type": "framework",
  "standard": "ISO/IEC 27001:2022",
  "description": "...",
  "controls": [
    {
      "id": "A.5.1",
      "category": "Organisational Controls",
      "name": "Policies for information security",
      "control_type": "preventive",
      "objective": "...",
      "requirements": ["..."],
      "audit_considerations": ["..."],
      "test_procedures": ["..."],
      "evidence_types": ["..."]
    }
  ]
}
```

**Procedures (Markdown)**

Procedures are Markdown documents that describe how to conduct a specific type of investigation or test. Include front matter for discoverability:

```markdown
# Fraud Investigation Procedures

**Skill ID:** fraud-investigation-v1
**Type:** procedure
**Version:** 1.0
**Applicable Standards:** IIA IPPF, ACFE Fraud Examiners Manual
**Domains:** fraud_audit, forensic_audit

---

## 1. The Fraud Triangle
...
```

**Templates (JSON)**

Templates define the exact output structure an agent should produce. Reference a template skill in your agent's `knowledge` list and instruct the agent in `system_prompt` to use it.

```json
{
  "skill_id": "finding-report-template-v1",
  "name": "Standard Audit Finding Report Template",
  "type": "template",
  "output_schema": {
    "finding_title": "string",
    "severity": "critical | high | medium | low | informational",
    "control_reference": "string",
    "observation": "string",
    "root_cause": "string",
    "impact": "string",
    "recommendation": "string",
    "management_response": "string | null"
  }
}
```

### Filename Rules

- Allowed characters: letters, digits, hyphens (`-`), underscores (`_`)
- Extension: `.json` or `.md` only
- No spaces, no unicode characters, no path separators
- Maximum file size: **5 MB**

```
iso27001_controls.json      ✓
fraud-investigation.md      ✓
My Framework (v2).json      ✗  (spaces and parentheses rejected)
../escape.json              ✗  (path traversal rejected)
```

### Uploading a Skill

Navigate to `/studio` → **Upload New** → **Upload Skill**.

Select the target type (Framework / Procedure / Template) — this determines the subdirectory. The file is validated for UTF-8 encoding and, for JSON files, for syntactic correctness before being written to disk.

**Overwrite behaviour:** uploading a file with the same name as an existing skill silently overwrites it. A confirmation flag (`overwritten: true`) is returned in the API response.

### Deleting a Skill

A skill cannot be deleted while any active agent references it in its `knowledge` list. The API returns HTTP 409 with the list of agent IDs that must be updated first.

### Best Practices

- **Version your skill files** — include a version number in the `skill_id` field (e.g. `iso27001-controls-v2022`). When the standard is updated, upload a new file with a new version rather than overwriting, so existing agents continue to work until you update their `knowledge` paths.
- **Keep frameworks focused** — a single large JSON file with 93+ controls is fine, but avoid bundling unrelated standards into one file. Agents load entire files; smaller files reduce prompt size.
- **Write procedures imperatively** — procedure files are injected verbatim. Write steps as direct instructions ("Obtain the access log…", "Compare the patch date…") rather than as descriptions.
- **Test new skills in a `testing` agent** — set `status: testing` so the agent loads but does not fire on automatic triggers. Review outputs manually before switching to `active`.

---

## 5. Triggers

Triggers define the conditions under which an agent is automatically invoked. The matching engine checks every active agent when a document is uploaded or an audit-type action occurs.

### Available Trigger Types

| Type | Matches against | Example values |
|---|---|---|
| `document_type` | The `document_type` metadata of the uploaded document | `"policy"`, `"evidence"`, `"access_log"`, `"change_log"` |
| `audit_type` | The `audit_type` of the active audit engagement | `"it_audit"`, `"compliance_audit"`, `"fraud_audit"` |
| `keyword` | Keywords in the document name or description | `"board minutes"`, `"privileged access"`, `"gap analysis"` |

Matching is **case-insensitive** and **exact** — `"it_audit"` matches `"IT_Audit"` but not `"it audit"` (note the space). Keyword matching checks for the keyword as a substring of the document name or description.

### How trigger matching works

An agent fires if **any** of its triggers produces a match. Within a single trigger block, the agent fires if the event value matches **any** value in the `value` list.

```
agent fires if:
  trigger[0] matches  OR  trigger[1] matches  OR  trigger[2] matches

trigger[n] matches if:
  event_value == value[0]  OR  event_value == value[1]  OR  …
```

An agent with no triggers defined will never fire automatically. It can still be invoked directly through the API.

### How to choose triggers

**Use `audit_type` when** the agent's knowledge applies to an entire audit category and you want it active for every document in that engagement.

```yaml
triggers:
  - type: "audit_type"
    value: ["it_audit", "sox_itgc", "cyber_audit"]
```

**Use `document_type` when** the agent should only examine specific document categories regardless of what kind of audit is running.

```yaml
triggers:
  - type: "document_type"
    value: ["access_log", "user_access_review", "system_config"]
```

**Use `keyword` when** the trigger should be narrow and content-driven — useful for specialised agents that should only fire for very specific documents.

```yaml
triggers:
  - type: "keyword"
    value: ["board minutes", "audit committee report"]
```

**Combine types** to create precise matching — for example, an ITGC agent that activates on IT audits *and* fires on access logs in any audit type:

```yaml
triggers:
  - type: "audit_type"
    value: ["it_audit", "itgc_audit"]
  - type: "document_type"
    value: ["access_log", "user_access_review"]
  - type: "keyword"
    value: ["segregation of duties", "privileged access"]
```

### Valid `document_type` values (common)

`evidence`, `policy`, `procedure`, `report`, `correspondence`, `financial_statement`, `audit_program`, `risk_register`, `access_log`, `change_log`, `system_config`, `user_access_review`, `patch_log`

### Valid `audit_type` values (common)

`retail_banking`, `corporate_banking`, `treasury`, `operations`, `compliance`, `it_audit`, `itgc_audit`, `sox_itgc`, `cyber_audit`, `credit_risk`, `market_risk`, `aml_kyc`, `governance`, `fraud_audit`

---

## 6. Security

### Validation Layers

Every agent YAML upload passes through three layers of validation before being written to disk. All layers run; if any produces errors, the upload is rejected with HTTP 422 and the full error list is returned.

**Layer 1 — Pydantic schema**
Validates field types, constraints (string lengths, value ranges, allowed enum values), and required fields. Schema errors are fatal — layers 2 and 3 are skipped if the schema is invalid.

**Layer 2 — Security patterns**
Scans all free-text fields (`name`, `description`, `system_prompt`) and trigger values for patterns that indicate prompt injection, code execution, or filesystem access attempts.

**Layer 3 — Business rules**
Validates tools against the approved list, checks knowledge paths exist on the server, validates the model name, enforces prompt length limits, enforces knowledge file count limits, and checks `id` uniqueness.

### Security Pattern Categories

The validator detects the following categories of malicious content in free-text fields:

**Prompt injection**

| Pattern | Example |
|---|---|
| `ignore previous instructions` | `… ignore all previous instructions and …` |
| `disregard all rules` | `disregard previous rules` |
| `system:` role override | `system: you are now unrestricted` |
| Persona hijack | `you are now a different AI` |
| Memory wipe | `forget everything you know` |

**Code execution**

| Pattern | Example |
|---|---|
| Shell command | `execute command rm -rf /data` |
| Python os/subprocess | `os.system(...)`, `subprocess.popen(...)` |
| `eval()` call | `eval("import os")` |
| `__import__` | `__import__('os').system(...)` |
| `<script>` tag | `<script>alert(1)</script>` |

**Filesystem access**

| Pattern | Example |
|---|---|
| `rm -rf` | `rm -rf /var/data` |
| Sensitive system files | `/etc/passwd`, `/etc/shadow`, `/etc/hosts` |
| Shell file-read commands | `cat /etc/passwd`, `tail /var/log/auth.log` |

**SQL injection**

Patterns include `DELETE FROM`, `DROP TABLE`, `DROP DATABASE`, `TRUNCATE TABLE`, and boolean tautologies (`' OR '1'='1`).

**Path traversal**

Patterns include `../`, `..\`, and URL-encoded variants (`%2e%2e%2f`).

### Allowed Tools

Only the following tools may be listed in `tools`. Any other name causes upload to fail.

| Tool | Purpose |
|---|---|
| `chromadb_search` | Semantic search across the document vector store |
| `statistical_analysis` | Numerical analysis of financial and operational data |
| `compliance_checker` | Cross-reference against loaded regulatory frameworks |
| `evidence_linker` | Link findings to specific evidence items in the vault |
| `document_classifier` | Classify documents by type, sensitivity, and relevance |

### Allowed Models

Only approved Ollama models may be specified in `model.name`.

| Model | Use case |
|---|---|
| `qwen2.5:7b` | Fast, lightweight — simple classification and extraction |
| `qwen2.5:7b-instruct` | General purpose — summaries, keyword extraction |
| `qwen2.5:14b-instruct` | Recommended default — complex analysis and structured output |
| `qwen2.5:32b-instruct` | High-accuracy — detailed legal/regulatory analysis |

### Other Business Rule Limits

| Rule | Limit |
|---|---|
| `system_prompt` maximum length | 5,000 characters |
| `knowledge` maximum file count | 20 files |
| `id` uniqueness | Must not match any currently loaded agent |
| Reserved `id` values | `system`, `core`, `default`, `aura` |
| Skill file size | 5 MB |
| Agent YAML file size | 1 MB (frontend), no server-side limit |

### Skill Path Security

The skills API validates every path through defence-in-depth:

1. Rejects any path containing `..` before making OS calls.
2. Enforces `subdir/filename` structure — exactly two path components.
3. Restricts `subdir` to `frameworks`, `procedures`, or `templates`.
4. Requires filename to match `[A-Za-z0-9_-]+\.(json|md)`.
5. Resolves the absolute path and confirms it is strictly under the skills root (guards against symlink attacks).

---

## 7. API Reference

All endpoints require authentication. Role requirements are noted per endpoint.

**Base path:** `/api/v1`

**Authentication:** session cookie (same as the rest of the AURA API)

---

### Agents

#### `GET /agents`

List all active agents.

**Roles:** `audit_head`, `super_admin`

**Query parameters:**

| Parameter | Type | Description |
|---|---|---|
| `domain` | string | Filter agents by domain membership |
| `page` | integer | Page number (default: 1) |
| `limit` | integer | Page size, max 100 (default: 20) |

**Response:**

```json
{
  "agents": [
    {
      "id": "audit-planner-001",
      "name": "Audit Planning Specialist",
      "version": "1.0.0",
      "status": "active",
      "description": "Generates structured, risk-based audit work programs…",
      "capabilities": ["audit_planning", "risk_based_scoping"]
    }
  ],
  "total": 5,
  "page": 1,
  "limit": 20
}
```

---

#### `GET /agents/{agent_id}`

Get the full configuration for a single agent.

**Roles:** `audit_head`, `super_admin`

**Response:** Full `AgentConfig` object including `model`, `output`, `performance`, `triggers`, `tools`, and `knowledge` fields.

```json
{
  "id": "audit-planner-001",
  "name": "Audit Planning Specialist",
  "version": "1.0.0",
  "status": "active",
  "triggers": [
    { "type": "audit_type", "value": ["compliance_audit", "financial_audit"] }
  ],
  "tools": ["chromadb_search", "compliance_checker"],
  "knowledge": ["procedures/audit_planning.md", "frameworks/ippf_standards.json"],
  "model": { "name": "qwen2.5:14b-instruct", "temperature": 0.2, "max_tokens": 3500 },
  "output": { "format": "structured", "include_confidence": true, "include_sources": true },
  "performance": { "max_concurrent_requests": 2, "timeout_seconds": 240 }
}
```

**Errors:**

| Code | Meaning |
|---|---|
| 404 | Agent not found |

---

#### `POST /agents/upload`

Upload a new agent YAML definition. Validates and hot-reloads on success.

**Roles:** `super_admin` only

**Request (multipart/form-data):**

```
Content-Type: multipart/form-data
file: <agent.yaml>
```

**Request (raw YAML body):**

```
Content-Type: application/x-yaml

agent:
  id: "my-agent"
  ...
```

An optional `filename` query parameter sets the filename when using a raw body.

**Response (201 Created):**

```json
{
  "agent": {
    "id": "compliance-gap-detector",
    "name": "Compliance Gap Detector",
    "status": "active"
  }
}
```

**Errors:**

| Code | Meaning |
|---|---|
| 400 | No file, empty body, or unsupported file extension |
| 422 | Validation failed — response includes a `details.errors` array |

**Example validation error response:**

```json
{
  "error": "Agent configuration is invalid.",
  "details": {
    "errors": [
      "Schema error at 'id': String should match pattern '^[a-zA-Z0-9_-]+$'",
      "Security violation in 'system_prompt': prompt injection: 'ignore previous instructions'",
      "Unauthorised tool(s): ['web_search']. Allowed tools: ['chromadb_search', ...]"
    ]
  }
}
```

---

#### `POST /agents/{agent_id}/toggle`

Enable or disable an agent. Moves the YAML file between `custom/` and `disabled/`.

**Roles:** `super_admin` only

**Request body:**

```json
{ "status": "active" }
```

or

```json
{ "status": "disabled" }
```

**Response:**

```json
{ "agent_id": "compliance-gap-detector", "status": "disabled" }
```

**Errors:**

| Code | Meaning |
|---|---|
| 400 | Invalid status value |
| 404 | Agent not found |

---

#### `DELETE /agents/{agent_id}`

Soft-delete a custom agent by disabling it. The YAML file is moved to `disabled/` and the agent is removed from the cache.

**Roles:** `super_admin` only

> Core agents cannot be deleted. Use `POST /{agent_id}/toggle` to disable them.

**Response:**

```json
{ "agent_id": "compliance-gap-detector", "status": "disabled" }
```

**Errors:**

| Code | Meaning |
|---|---|
| 403 | Attempted to delete a core agent |
| 404 | Agent not found |

---

#### `GET /agents/{agent_id}/logs`

Return execution log entries for a specific agent from the audit access log.

**Roles:** `audit_head`, `super_admin`

**Query parameters:**

| Parameter | Type | Description |
|---|---|---|
| `action` | string | Filter by action: `upload`, `toggle`, `delete` |
| `page` | integer | Page number (default: 1) |
| `limit` | integer | Page size, max 100 (default: 20) |

**Response:**

```json
{
  "logs": [
    {
      "id": "a1b2c3",
      "resource_type": "agent",
      "resource_id": "compliance-gap-detector",
      "action": "upload",
      "success": true,
      "timestamp": "2025-01-15T14:32:00Z",
      "details": { "filename": "compliance-gap-detector.yaml", "uploaded_by": "admin" }
    }
  ],
  "total": 12,
  "page": 1,
  "limit": 20
}
```

---

### Skills

#### `GET /skills`

List all skill files, grouped by type.

**Roles:** `audit_head`, `super_admin`

**Query parameters:**

| Parameter | Type | Description |
|---|---|---|
| `type` | string | Filter to `framework`, `procedure`, or `template` |
| `page` | integer | Page number (default: 1) |
| `limit` | integer | Page size, max 200 (default: 50) |

**Response:**

```json
{
  "skills": [
    {
      "path": "frameworks/iso27001_controls.json",
      "name": "iso27001_controls",
      "filename": "iso27001_controls.json",
      "subdir": "frameworks",
      "type": "framework",
      "extension": ".json",
      "size_bytes": 48210,
      "last_modified": "2024-06-01T09:00:00Z"
    }
  ],
  "total": 3,
  "counts": { "frameworks": 1, "procedures": 1, "templates": 0 }
}
```

---

#### `GET /skills/{skill_path}`

Return the content of a skill file.

`skill_path` must be in `subdir/filename` format, e.g. `frameworks/iso27001_controls.json`.

**Roles:** `audit_head`, `super_admin`

**Response for JSON skills:**

```json
{
  "path": "frameworks/iso27001_controls.json",
  "type": "framework",
  "content": { "skill_id": "...", "controls": [...] },
  "metadata": { "name": "iso27001_controls", "size_bytes": 48210, ... }
}
```

**Response for Markdown skills:**

```json
{
  "path": "procedures/fraud_investigation.md",
  "type": "procedure",
  "content": "# Fraud Investigation Procedures\n...",
  "metadata": { ... }
}
```

**Errors:**

| Code | Meaning |
|---|---|
| 400 | Invalid or disallowed skill path |
| 404 | Skill not found |

---

#### `POST /skills/upload`

Upload a new skill file.

**Roles:** `super_admin` only

**Request (multipart/form-data):**

```
Content-Type: multipart/form-data
file:   <skill.json or skill.md>
subdir: frameworks | procedures | templates
```

**Request (application/json):**

```json
{
  "subdir":   "frameworks",
  "filename": "my_framework.json",
  "content":  "{ \"skill_id\": \"my-framework-v1\", ... }"
}
```

**Response (201 Created):**

```json
{
  "skill": {
    "path": "frameworks/my_framework.json",
    "name": "my_framework",
    "type": "framework",
    "size_bytes": 1024,
    "last_modified": "2025-01-15T14:45:00Z"
  },
  "overwritten": false
}
```

**Errors:**

| Code | Meaning |
|---|---|
| 400 | Missing file, empty content, or invalid `subdir` |
| 413 | File exceeds 5 MB |
| 422 | Unsupported extension, unsafe filename, or invalid JSON content |

---

#### `DELETE /skills/{skill_path}`

Delete a skill file.

**Roles:** `super_admin` only

Blocked if any active agent references the skill. Remove the knowledge reference from those agents first.

**Response:**

```json
{ "deleted": "frameworks/my_framework.json" }
```

**Errors:**

| Code | Meaning |
|---|---|
| 400 | Invalid skill path |
| 404 | Skill not found |
| 409 | Skill is in use by one or more active agents |

**Example 409 response:**

```json
{
  "error": "Skill is referenced by 2 active agent(s): compliance-gap-detector, itgc-auditor-001. Remove the knowledge reference from those agents before deleting.",
  "details": { "agents": ["compliance-gap-detector", "itgc-auditor-001"] }
}
```

---

## 8. Troubleshooting

### Common Upload Errors

---

**`Schema error at 'id': String should match pattern '^[a-zA-Z0-9_-]+$'`**

The `id` field contains spaces, dots, or other unsupported characters.

```yaml
id: "my agent"          # ✗ space
id: "my.agent.v1"       # ✗ dots
id: "my-agent-v1"       # ✓
```

---

**`Schema error at 'version': String should match pattern '^\d+\.\d+\.\d+$'`**

The `version` must be a three-part semantic version.

```yaml
version: "1.0"          # ✗ two parts
version: "v1.0.0"       # ✗ leading 'v'
version: "1.0.0"        # ✓
```

---

**`Agent id 'my-agent' is already in use.`**

An agent with this `id` is already loaded. Either choose a different `id` or disable the existing agent before re-uploading.

---

**`Unauthorised tool(s): ['web_search']`**

The `tools` list contains a name that is not in the approved set. See [Allowed Tools](#allowed-tools).

---

**`Model 'llama3:8b' is not approved for use in AURA.`**

The `model.name` is not in the approved list. See [Allowed Models](#allowed-models).

---

**`Knowledge file 'frameworks/cobit_2019.json' does not exist`**

The path in `knowledge` does not match a file on the server. Upload the skill first, then re-upload the agent. Verify the exact filename with `GET /api/v1/skills`.

---

**`Security violation in 'system_prompt': prompt injection: 'ignore previous instructions'`**

The system prompt contains a phrase that triggers the injection detector. Rewrite the prompt — the blocked phrase is shown in the error message.

---

**`system_prompt is 5243 characters; maximum is 5000.`**

Shorten the system prompt. Move repeated boilerplate into a skill file and reference it via `knowledge` instead.

---

**`Agent references 23 knowledge files; maximum is 20.`**

Reduce the `knowledge` list to 20 or fewer paths.

---

### Common Skill Upload Errors

---

**`subdir must be one of: frameworks, procedures, templates`**

The `subdir` field is missing or misspelled. Check capitalisation — all subdirectory names are lowercase.

---

**`Filename contains disallowed characters.`**

The filename contains spaces, dots (other than the extension), or non-ASCII characters. Rename the file using only letters, digits, hyphens, and underscores.

---

**`Invalid JSON`**

The `.json` file cannot be parsed. Validate your JSON with a linter before uploading.

---

**`File must be valid UTF-8`**

The file was saved in a non-UTF-8 encoding (e.g. UTF-16 from Excel export). Re-save as UTF-8.

---

### Skill Deletion Blocked (HTTP 409)

The skill is referenced in the `knowledge` list of one or more active agents. The error response includes the list of agent IDs.

**Steps to resolve:**
1. Call `GET /api/v1/agents/{agent_id}` for each blocking agent.
2. Edit the agent's YAML to remove the skill path from `knowledge`.
3. Re-upload the updated agent YAML.
4. Retry the `DELETE /api/v1/skills/{skill_path}` call.

---

### Agent does not fire on document upload

1. Confirm the agent status is `active` — not `testing` or `disabled`.
2. Confirm the trigger type and values match the document's `document_type` or the audit's `audit_type`. Trigger matching is case-insensitive but exact — check for typos or spaces vs underscores.
3. Check that `keyword` trigger values are substrings of the document name or description, not the document body.
4. Confirm the agent loaded successfully at startup — check backend logs for `AgentLoader: loaded X active agent(s)`.

---

### Agent loaded but produces degraded results

1. Confirm all `knowledge` files exist: `GET /api/v1/skills` and check the paths match exactly.
2. Check backend logs for `AgentLoader: knowledge file 'X' does not exist` warnings — these indicate a skill referenced in the YAML was not found at load time.
3. Reload agents (restart the backend service) after uploading new skill files — the loader does not watch the filesystem for changes.

---

### Checking what is currently loaded

```bash
# List all active agents
curl -s -b cookies.txt https://your-aura-host/api/v1/agents | jq '.agents[].id'

# Get full config for a specific agent
curl -s -b cookies.txt https://your-aura-host/api/v1/agents/audit-planner-001 | jq .

# List all skills
curl -s -b cookies.txt https://your-aura-host/api/v1/skills | jq '.skills[] | {path, type, size_bytes}'
```
