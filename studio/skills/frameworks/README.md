---
# Compliance Frameworks

JSON files defining compliance and control frameworks used by AURA agents for
risk assessment, control mapping, and gap analysis.

## File format

```json
{
  "id": "iso-27001",
  "name": "ISO/IEC 27001:2022",
  "version": "2022",
  "description": "Information security management system standard",
  "domains": [
    {
      "id": "A.5",
      "name": "Organisational controls",
      "controls": [
        {
          "id": "A.5.1",
          "title": "Policies for information security",
          "description": "...",
          "type": "preventive"
        }
      ]
    }
  ]
}
```

## Naming convention

```
<standard>_<year>.json
```

Examples: `iso_27001_2022.json`, `coso_2013.json`, `cobit_2019.json`, `ndpc_ghana_2023.json`
