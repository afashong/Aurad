---
# Agents

This directory holds all AI agent definitions for AURA's Skills & Agents Studio.

Each agent is a JSON file describing its name, role, capabilities, model configuration,
and system prompt. The backend loads agents from `core/` and `custom/` on startup
and watches for changes at runtime.

## Subdirectories

| Directory  | Purpose |
|------------|---------|
| `core/`     | Built-in agents shipped with AURA. Do not modify unless upgrading the system. |
| `custom/`   | User-uploaded agents. Drop a valid agent JSON here to activate it immediately. |
| `disabled/` | Move an agent file here to deactivate it without deleting it. |

## Agent file format

```json
{
  "id": "unique-agent-id",
  "name": "Human-readable name",
  "version": "1.0.0",
  "description": "What this agent does",
  "model": "llama3.1",
  "temperature": 0.3,
  "system_prompt": "You are ...",
  "capabilities": ["audit_analysis", "risk_scoring"],
  "enabled": true
}
```
