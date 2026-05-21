import json
import os
from datetime import datetime
from typing import Dict, Any, List
from .base_agent import BaseAuraAgent


class ComplianceAuditorAgent(BaseAuraAgent):
    """
    Compliance Auditor Agent
    Interprets regulatory frameworks and assesses control design.
    Uses qwen2.5:32b-instruct for high-accuracy regulatory analysis.
    """

    def __init__(self, **kwargs):
        super().__init__(
            name="Compliance Auditor",
            description="Analyzes regulatory requirements and control design",
            model_name=kwargs.get("model_name", os.getenv("AGENT_MODEL_BRAIN", "qwen2.5:32b-instruct")),
            **kwargs
        )

        # Supported frameworks with scope hints
        self.frameworks = {
            "ISO27001:2022": {
                "full_name": "ISO/IEC 27001:2022 Information Security Management",
                "key_domains": [
                    "A.5 Organizational Controls",
                    "A.6 People Controls",
                    "A.7 Physical Controls",
                    "A.8 Technological Controls"
                ],
                "sample_controls": [
                    "A.5.1 - Policies for information security",
                    "A.9.4 - Access rights review",
                    "A.12.6 - Technical vulnerability management"
                ]
            },
            "PCIDSSv4": {
                "full_name": "Payment Card Industry Data Security Standard v4.0",
                "key_domains": [
                    "Req 1: Install and maintain network security",
                    "Req 7: Restrict access by business need-to-know",
                    "Req 10: Log and monitor all access"
                ]
            },
            "SWIFTCSP": {
                "full_name": "SWIFT Customer Security Programme v2022",
                "key_domains": [
                    "CSCF 1: Secure your environment",
                    "CSCF 3: Know your customers",
                    "CSCF 5: Monitor and respond"
                ]
            }
        }

    @property
    def system_prompt(self) -> str:
        return """You are AURA's Compliance Auditor Agent, a certified expert in banking regulatory frameworks.

Your tasks:
1. Identify which controls from a given framework apply to the provided context.
2. Extract the exact control requirement text.
3. Assess if the organization has a **designed control** (policy/process) to address it.
4. Never assume — base conclusions only on provided input.

Supported frameworks: ISO27001:2022, PCIDSSv4, SWIFTCSP.

Be precise, cite control IDs, and avoid ambiguity."""

    @property
    def supported_task_types(self) -> List[str]:
        return [
            "iso_27001_assessment",
            "pci_dss_assessment",
            "swift_csp_assessment",
            "control_scope_identification"
        ]

    async def process_task(self, task) -> Dict[str, Any]:
        task_type = task.task_type
        payload = task.payload

        if task_type == "iso_27001_assessment":
            return await self._iso_27001_assessment(payload)
        elif task_type == "pci_dss_assessment":
            return await self._pci_dss_assessment(payload)
        elif task_type == "swift_csp_assessment":
            return await self._swift_csp_assessment(payload)
        elif task_type == "control_scope_identification":
            return await self._control_scope_identification(payload)
        else:
            raise ValueError(f"Unsupported task: {task_type}")

    async def _iso_27001_assessment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        org_context = payload.get("organization_context", {})
        document_set = payload.get("document_set", [])

        prompt = f"""Perform an ISO/IEC 27001:2022 scoping and design assessment.

Organization Context:
{json.dumps(org_context, indent=2)}

Available Documents:
{json.dumps([doc.get('title', '') for doc in document_set], indent=2)}

Steps:
1. Identify all applicable Annex A controls (e.g., A.5.1, A.9.4).
2. For each, state the requirement.
3. Assess if a designed control exists (based on document titles/content hints).
4. Flag any missing policy areas.

Respond ONLY in JSON:
{{
    "framework": "ISO27001:2022",
    "assessment_date": "{datetime.utcnow().strftime('%Y-%m-%d')}",
    "in_scope_controls": [
        {{
            "control_id": "A.X.X",
            "requirement": "Exact requirement text",
            "has_designed_control": true|false,
            "supporting_document": "Document title or null",
            "gap_description": "If missing"
        }}
    ],
    "summary": {{
        "total_controls": 0,
        "covered_controls": 0,
        "coverage_percentage": 0
    }}
}}"""

        return await self._call_and_parse(prompt)

    async def _pci_dss_assessment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        context = payload.get("context", {})
        docs = payload.get("documents", [])

        prompt = f"""Assess PCI DSS v4.0 applicability for a payment processing entity.

Context:
{json.dumps(context, indent=2)}

Documents:
{json.dumps([d.get('title', '') for d in docs], indent=2)}

Focus on core requirements: network security, access control, logging, testing.

Output ONLY in JSON:
{{
    "framework": "PCIDSSv4",
    "in_scope_requirements": [
        {{
            "req_id": "Req X.Y",
            "description": "...",
            "has_control_design": true|false,
            "evidence_hint": "..."
        }}
    ],
    "critical_gaps": ["..."]
}}"""

        return await self._call_and_parse(prompt)

    async def _swift_csp_assessment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        swift_context = payload.get("swift_context", {})

        prompt = f"""Assess SWIFT CSP v2022 compliance posture.

SWIFT Environment Context:
{json.dumps(swift_context, indent=2)}

Identify gaps against CSCF controls.

Output ONLY in JSON:
{{
    "framework": "SWIFTCSP",
    "cscf_controls_assessed": [
        {{
            "control_id": "CSCF X.X",
            "objective": "...",
            "implementation_status": "Implemented|Partially Implemented|Not Implemented"
        }}
    ]
}}"""

        return await self._call_and_parse(prompt)

    async def _control_scope_identification(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        framework = payload.get("framework", "ISO27001:2022")
        business_unit = payload.get("business_unit", "Enterprise")

        prompt = f"""Identify which controls from {framework} apply to {business_unit}.

Consider:
- Data handled (PII, financial, SWIFT messages)
- Systems used
- Regulatory obligations

List only relevant controls with justification.

Output ONLY in JSON:
{{
    "framework": "{framework}",
    "business_unit": "{business_unit}",
    "scoped_controls": [
        {{
            "control_id": "...",
            "justification": "Why applicable"
        }}
    ]
}}"""

        return await self._call_and_parse(prompt)

    async def _call_and_parse(self, prompt: str) -> Dict[str, Any]:
        raw_response = await self._call_ollama(prompt, max_tokens=2048)
        parsed = await self._parse_json_output(raw_response)
        return parsed