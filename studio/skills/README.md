---
# Skills

Modular knowledge packages that augment AURA's agents. Skills are passive assets —
they do not run code, they provide structured content (frameworks, procedures,
templates) that agents reference during task execution.

## Subdirectories

| Directory    | Purpose |
|--------------|---------|
| `frameworks/`  | Compliance and control frameworks in JSON (e.g. ISO 27001, COSO, COBIT). |
| `procedures/`  | Step-by-step audit procedures written in Markdown. |
| `templates/`   | Reusable output templates in JSON (reports, findings, workpapers). |

## How skills are loaded

The backend indexes all files in these directories on startup and re-indexes on
change. Agents reference skills by their filename (without extension) in their
`capabilities` array.
