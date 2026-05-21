---
# System Prompts

Identity and behavioural prompts injected at the start of every agent session.
These define who the agent is, its tone, constraints, and ethical guardrails.

A system prompt file should answer:
- What is this agent's role?
- What can and cannot it do?
- What tone and format should it use?
- What data sources is it allowed to reference?

## Naming convention

```
<agent_id>_system.txt
```

Examples: `risk_analyst_system.txt`, `compliance_checker_system.txt`, `report_writer_system.txt`

## Tips

- Keep system prompts concise — under 500 tokens where possible.
- Do not include task-specific instructions here; use `../task_prompts/` for those.
- Always include a guardrail clause: "Do not fabricate findings or cite sources you have not been given."
