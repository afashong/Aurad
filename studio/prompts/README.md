---
# Prompts

Reusable prompt files that agents load at runtime. Separating prompts from agent
definitions allows prompt engineers to tune behaviour without touching agent JSON
or redeploying the application.

## Subdirectories

| Directory        | Purpose |
|------------------|---------|
| `system_prompts/`  | High-level identity and behaviour prompts injected at the start of every conversation. |
| `task_prompts/`    | Focused prompts for specific tasks (summarisation, risk scoring, gap analysis, etc.). |

## File format

Plain text (`.txt`) or Markdown (`.md`). Use `{{variable}}` syntax for placeholders
that the backend substitutes at render time.

Example placeholders: `{{user_name}}`, `{{audit_title}}`, `{{risk_level}}`, `{{current_date}}`
