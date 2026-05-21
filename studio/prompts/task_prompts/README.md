---
# Task Prompts

Focused, single-purpose prompts for specific audit tasks. These are composed with
a system prompt and user input at runtime to produce a full LLM context.

## Naming convention

```
<task_name>.txt
```

Examples:
- `risk_score_finding.txt`
- `summarise_audit_report.txt`
- `gap_analysis_framework.txt`
- `draft_management_letter.txt`
- `classify_document.txt`

## Tips

- One file per task — keep them focused.
- Use `{{variable}}` placeholders for dynamic content injected by the backend.
- Document expected placeholders in a comment at the top of each file:

```
# Variables: {{finding_title}}, {{finding_description}}, {{risk_rating}}
```
