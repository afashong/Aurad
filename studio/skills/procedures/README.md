---
# Audit Procedures

Markdown files containing step-by-step audit procedures. Agents ingest these
during planning and fieldwork phases to guide their analysis and recommendations.

## File format

Each file is standard Markdown. Use the following front-matter block at the top
so the backend can index it correctly:

```markdown
---
id: cash-count-procedure
title: Physical Cash Count Procedure
domain: treasury
risk_areas: [cash, fraud, reconciliation]
applicable_standards: [IIA-2240, ecobank-ops-manual-v3]
---

## Objective
...

## Steps
1. ...
2. ...

## Evidence Required
- ...
```

## Naming convention

```
<domain>_<procedure_name>.md
```

Examples: `treasury_cash_count.md`, `it_access_review.md`, `finance_bank_reconciliation.md`
