# AURA v2: The Global Rollout

**Scale:** 47 Affiliates | 45 Countries | Full Autonomy
**Prerequisite:** V1 EPI pilot successfully completed and stabilized
**Architecture Model:** AI-Driven Distributed Mesh with Per-Affiliate Tenant Isolation

---

## From EPI Monolith to Global Mesh

V1 proved the core audit engine works. V2 is the architectural transformation that makes AURA safe, legal, and performant across 45 different legal jurisdictions, 47 organizational entities, and the full complexity of Ecobank Group operations.

The migration is not a rewrite — it is a controlled expansion of the V1 foundation.

---

## The Jarvis Core: Autonomous Orchestration Upgrade

The V1 orchestrator is a reliable sequential pipeline. For V2, it must become a predictive, self-directing engine.

### Phase A: Agent Memory Layer
Each agent must maintain per-audit working memory:
- Store intermediate reasoning in a `agent_memory` PostgreSQL table scoped to `(audit_id, agent_name)`
- Agents query their own prior reasoning before each LLM call
- Cross-audit learning: aggregate findings become training signal for model fine-tuning

### Phase B: Semantic Intent Router
Replace the keyword `if/elif` query classifier with a lightweight intent classification model:
- Train a small classifier on labeled AURA query history from EPI pilot
- Route to correct RAG collection with >90% accuracy
- Fallback to Qwen 7b for ambiguous queries

### Phase C: Confidence Scoring + Human-in-the-Loop Gates
All agent outputs must carry a confidence score:
- `confidence < 0.7`: Flag for human review before report is finalized
- `confidence >= 0.85`: Auto-proceed in workflow
- `confidence >= 0.95`: Eligible for full autonomous report generation
- Every generated report logs its confidence score and evidence citations in the DB

### Phase D: Predictive Infrastructure Monitoring
The `AnomalyDetectorAgent` evolves from reactive analysis to predictive monitoring:
- Continuous ingestion of EPI infrastructure telemetry
- Drift detection running on a scheduled 4-hour cycle across all affiliates
- Predictive alerting: "Affiliate X's config shows pattern consistent with pre-breach state observed in past 3 incidents"

---

## Tier 1 DB Final Form: Global Geo-Replicated Architecture

### Multi-Tenant Schema (required for V2 go-live)

Every core table gains tenant isolation:
```sql
-- Every core table requires these columns
ALTER TABLE audits     ADD COLUMN affiliate_id VARCHAR(10) NOT NULL;
ALTER TABLE audits     ADD COLUMN country_code CHAR(2)    NOT NULL;
ALTER TABLE reports    ADD COLUMN affiliate_id VARCHAR(10) NOT NULL;
ALTER TABLE documents  ADD COLUMN affiliate_id VARCHAR(10) NOT NULL;
ALTER TABLE users      ADD COLUMN affiliate_id VARCHAR(10) NOT NULL;

-- Row-level security policy (PostgreSQL)
CREATE POLICY affiliate_isolation ON audits
    USING (affiliate_id = current_setting('app.current_affiliate'));
```

ChromaDB collections namespaced per affiliate:
- `{affiliate_id}_audit_policies`
- `{affiliate_id}_regulations`
- `{affiliate_id}_past_audits`

### Geo-Replication Topology

```
[Primary DB — EPI / Togo]
        |
   [Replication stream]
   /         |         \
[West Africa  [East Africa  [Europe/
  Region DB]   Region DB]   MENA DB]
```

- Primary writes at EPI
- Regional read replicas for low-latency audit queries
- 3-region failover for 99.99% availability SLA
- PostgreSQL logical replication or Citus for sharding

### Migration Strategy from V1 to V2
1. Alembic migration adds `affiliate_id` / `country_code` with default `'EPI'` / `'TG'` (backfill V1 data)
2. Row-level security policies enabled progressively affiliate by affiliate
3. Each new affiliate onboards to their own namespace without touching V1 data

---

## Regulatory Sharding: 45-Country Compliance Engine

Each affiliate operates under a unique regulatory overlay. V2 introduces a `regulatory_profile` configuration system:

```python
REGULATORY_PROFILES = {
    "NG": {  # Nigeria
        "frameworks": ["ISO27001", "CBN_POLICY", "NDPR"],
        "data_residency": "in_country",
        "audit_retention_years": 7,
        "pii_encryption": "required"
    },
    "GH": {  # Ghana
        "frameworks": ["ISO27001", "BOG_CYBERSECURITY"],
        "data_residency": "ecowas_region",
        "audit_retention_years": 5
    },
    "FR": {  # France
        "frameworks": ["ISO27001", "GDPR", "DORA"],
        "data_residency": "eu_only",
        "audit_retention_years": 5,
        "gdpr_dpa_required": True
    },
    # ... 45 total profiles
}
```

The orchestrator selects the correct compliance workflow based on `affiliate.country_code` at workflow initiation — no manual selection required.

---

## Distributed Ollama Topology Decision

Two viable deployment models — one must be chosen before V2 architecture is finalized:

### Option A: Hub-and-Spoke (Recommended for Cost)
- Central GPU cluster at EPI handles all LLM inference
- Affiliates connect via secure gRPC tunnel
- **Pro:** One set of servers, one model management surface
- **Con:** Cross-border data flow (requires legal sign-off per country)
- **Mitigation:** Process only metadata + anonymized query text at hub; raw documents stay at affiliate

### Option B: Edge Deployment (Recommended for Data Sovereignty)
- Each regional hub (West Africa, East Africa, Europe/MENA) runs its own Ollama server
- Affiliate data never leaves its regulatory region
- **Pro:** Full data sovereignty compliance
- **Con:** 3× hardware cost; model version synchronization complexity

**Recommendation:** Start with Option A for ECOWAS affiliates (shared regulatory zone), use Option B for EU affiliates where GDPR requires data residency.

---

## V2 Success Metrics

| Metric | Target |
|---|---|
| Response latency (RAG query) | < 100ms for any of 47 affiliates |
| Audit workflow completion rate | > 99% |
| Cross-affiliate data isolation | Zero cross-affiliate data leaks (verified by quarterly pen test) |
| New country onboarding time | < 24 hours (zero-touch deployment via affiliate config) |
| Agent confidence accuracy | > 85% of auto-approved reports confirmed correct by human reviewers |
| Model consistency | < 5% variance in risk scores for identical inputs across all affiliates |
| Regulatory coverage | 45 country profiles defined and tested |
| System uptime | 99.99% across all affiliates |

---

## V2 Phased Rollout: Affiliate Onboarding Order

**Recommended sequence** (risk-adjusted, starting with highest operational similarity to EPI):

| Phase | Affiliates | Rationale |
|---|---|---|
| Phase 1 | EPI → Nigeria, Ghana, Côte d'Ivoire | ECOWAS zone, similar regulatory base |
| Phase 2 | Kenya, Tanzania, Uganda, Rwanda | East Africa hub, similar CBK/BOU frameworks |
| Phase 3 | South Africa, Mozambique, Zimbabwe | POPIA-specific data residency work |
| Phase 4 | France, UK, UAE | GDPR/DORA compliance layer, Option B topology |
| Phase 5 | Remaining 30+ affiliates | Automated onboarding via affiliate config profiles |

---

## What Must NOT Change Between V1 and V2

The following V1 components are proven and must be preserved:

- `AuditReportProcessor` ECAP parsing logic — battle-tested on EPI documents
- 3-tier RBAC model — maps correctly to Ecobank governance hierarchy
- 18 audit workflow definitions — covers required compliance frameworks
- Document ingestion pipeline architecture
- `XLSXProcessor` control matrix handling
- JWT + LDAP authentication pattern (extend, don't replace)

---

## V2 Technology Additions (Delta from V1)

| Component | V1 | V2 Addition |
|---|---|---|
| Task queue | None | Celery + Redis |
| Vector DB | ChromaDB local | Qdrant Cloud / pgvector (HA, namespaced) |
| DB topology | Single PostgreSQL | Primary + 3 regional read replicas |
| Observability | File logging | OpenTelemetry + Grafana + Loki |
| LLM routing | Keyword classifier | Trained intent classifier |
| Agent memory | None | PostgreSQL `agent_memory` table per audit |
| Confidence | None | Per-output confidence scoring |
| Regulatory | Manual | `regulatory_profile` per country code |
| Onboarding | Manual config | Automated affiliate provisioning pipeline |
