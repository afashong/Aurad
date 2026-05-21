---
# Templates

JSON templates used by agents to generate structured outputs — audit reports,
finding sheets, workpapers, and management letters.

## File format

```json
{
  "id": "audit-report-standard",
  "name": "Standard Audit Report",
  "type": "report",
  "version": "1.0.0",
  "sections": [
    {
      "id": "executive_summary",
      "title": "Executive Summary",
      "required": true,
      "prompt_hint": "Summarise the overall audit opinion and key findings in 3-5 sentences."
    },
    {
      "id": "findings",
      "title": "Detailed Findings",
      "required": true,
      "repeatable": true
    }
  ]
}
```

## Naming convention

```
<output_type>_<variant>.json
```

Examples: `report_standard.json`, `report_executive.json`, `finding_high_risk.json`, `workpaper_it_audit.json`
