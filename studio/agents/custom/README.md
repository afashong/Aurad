---
# Custom Agents

User-uploaded agent definitions. Any valid `.json` agent file placed here is
automatically picked up by the backend without a restart or code change.

## How to add an agent

1. Create a JSON file following the agent schema (see `../README.md`).
2. Give it a unique `id` that does not clash with any core agent.
3. Drop it in this directory.
4. The backend will load it within the next polling cycle (default: 30 seconds).

## How to disable an agent

Move the file to `../disabled/`. Do not delete it — keep it for reference.

## Naming convention

```
<domain>_<function>_agent.json
```

Examples: `hr_risk_scoring_agent.json`, `finance_compliance_agent.json`
