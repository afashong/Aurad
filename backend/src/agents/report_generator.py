import json
import os
from typing import Dict, Any, List
from .base_agent import BaseAuraAgent


class ReportGeneratorAgent(BaseAuraAgent):
    """
    Report Generator Agent
    Produces audit-ready compliance and risk reports from agent findings.
    Uses qwen2.5:32b-instruct for high-quality narrative generation.
    """

    def __init__(self, **kwargs):
        super().__init__(
            name="Report Generator",
            description="Generates structured compliance and risk reports",
            model_name=kwargs.get("model_name", os.getenv("AGENT_MODEL_BRAIN", "qwen2.5:32b-instruct")),
            **kwargs
        )

    @property
    def system_prompt(self) -> str:
        return """You are AURA's Report Generator Agent, a professional audit documentation specialist.

Your responsibilities:
1. Transform technical agent outputs into clear, executive-friendly reports.
2. Follow Ecobank's audit report templates (ISO 27001 SoA, PCI DSS RoC, Risk Register).
3. Include:
   - Executive summary
   - Detailed findings per control
   - Risk ratings with justification
   - Recommendations and action items
4. Never invent data — only use provided inputs.
5. Output in requested format: JSON, Markdown, or HTML.

Be concise, factual, and audit-ready."""

    @property
    def supported_task_types(self) -> List[str]:
        return [
            "generate_conformity_report",
            "generate_roc",
            "generate_risk_register",
            "generate_evidence_summary",
            "generate_executive_brief"
        ]

    async def process_task(self, task) -> Dict[str, Any]:
        task_type = task.task_type
        payload = task.payload

        if task_type == "generate_conformity_report":
            return await self._generate_conformity_report(payload)
        elif task_type == "generate_roc":
            return await self._generate_roc(payload)
        elif task_type == "generate_risk_register":
            return await self._generate_risk_register(payload)
        elif task_type == "generate_evidence_summary":
            return await self._generate_evidence_summary(payload)
        elif task_type == "generate_executive_brief":
            return await self._generate_executive_brief(payload)
        else:
            raise ValueError(f"Unsupported task: {task_type}")

    async def _generate_conformity_report(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        framework = payload.get("framework", "ISO27001:2022")
        controls_assessed = payload.get("controls_assessed", [])
        evidence_results = payload.get("evidence_results", [])
        risk_scores = payload.get("risk_scores", [])

        prompt = f"""Generate a conformity report for {framework}.

Input Data:
- Controls Assessed: {json.dumps(controls_assessed, indent=2)}
- Evidence Validation Results: {json.dumps(evidence_results, indent=2)}
- Risk Scores: {json.dumps(risk_scores, indent=2)}

Structure the report as:
1. Executive Summary
2. Scope & Methodology
3. Control-by-Control Assessment Table:
   - Control ID
   - Requirement
   - Evidence Status (Valid/Invalid)
   - Risk Rating (1–5)
   - Recommendation
4. Overall Conformity Statement

Output ONLY in this JSON format:
{{
    "report_type": "conformity_report",
    "framework": "{framework}",
    "executive_summary": "...",
    "control_assessments": [
        {{
            "control_id": "...",
            "requirement": "...",
            "evidence_status": "valid|invalid|partial",
            "risk_rating": 1-5,
            "recommendation": "..."
        }}
    ],
    "overall_conformity": "compliant|non-compliant|partially compliant",
    "generated_at": "ISO8601 timestamp"
}}"""

        return await self._call_and_parse(prompt)

    async def _generate_roc(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        requirements_assessed = payload.get("in_scope_requirements", [])
        evidence_results = payload.get("evidence_results", [])
        critical_gaps = payload.get("critical_gaps", [])
        context = payload.get("context", {})

        prompt = f"""Generate a PCI DSS v4.0 Report on Compliance (RoC).

Assessment Context:
{json.dumps(context, indent=2)}

In-Scope Requirements Assessed:
{json.dumps(requirements_assessed, indent=2)}

Evidence Validation Results:
{json.dumps(evidence_results, indent=2)}

Critical Gaps Identified:
{json.dumps(critical_gaps, indent=2)}

Structure the RoC as:
1. Executive Summary — overall compliance posture
2. Scope Definition — cardholder data environment (CDE) boundary
3. Requirement-by-Requirement Assessment Table:
   - Req ID, Description, Testing Method, Result (In Place / Not In Place / N/A), Evidence Reference
4. Open Findings and Remediation Timeline
5. Overall Compliance Declaration

Output ONLY in JSON:
{{
    "report_type": "PCI_DSS_ROC",
    "framework": "PCIDSSv4",
    "executive_summary": "...",
    "scope_definition": "...",
    "requirement_assessments": [
        {{
            "req_id": "Req X.Y",
            "description": "...",
            "testing_method": "...",
            "result": "In Place|Not In Place|N/A",
            "evidence_reference": "..."
        }}
    ],
    "open_findings": [
        {{
            "req_id": "Req X.Y",
            "gap_description": "...",
            "remediation_deadline_days": 30
        }}
    ],
    "overall_compliance": "Compliant|Non-Compliant|Partially Compliant",
    "generated_at": "ISO8601 timestamp"
}}"""

        return await self._call_and_parse(prompt)

    async def _generate_risk_register(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        risks = payload.get("risks", [])
        department = payload.get("department", "Enterprise")

        prompt = f"""Generate an enterprise risk register for {department}.

Risks Input:
{json.dumps(risks, indent=2)}

Include for each risk:
- ID (e.g., RISK-001)
- Description
- Likelihood (1–5)
- Impact (1–5)
- Risk Rating (1–5)
- Owner (default: Control Owner)
- Mitigation Status
- Deadline (suggest 30/60/90 days based on severity)

Output ONLY in JSON:
{{
    "register_name": "Enterprise Risk Register - {department}",
    "risks": [
        {{
            "risk_id": "RISK-XXX",
            "description": "...",
            "likelihood": 1-5,
            "impact": 1-5,
            "risk_rating": 1-5,
            "owner": "...",
            "mitigation_status": "Open|In Progress|Closed",
            "deadline_days": 30|60|90
        }}
    ],
    "summary_stats": {{
        "critical_risks": 0,
        "high_risks": 0,
        "total_open": 0
    }}
}}"""

        return await self._call_and_parse(prompt)

    async def _generate_evidence_summary(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        documents = payload.get("documents", [])
        validation_results = payload.get("validation_results", [])

        prompt = f"""Generate a summary of all submitted evidence.

Documents:
{json.dumps(documents, indent=2)}

Validation Results:
{json.dumps(validation_results, indent=2)}

Summarize:
- Total documents processed
- Valid vs invalid count
- Top 3 gaps observed
- Recommendations for evidence collection

Output ONLY in JSON:
{{
    "summary_title": "Evidence Submission Summary",
    "total_documents": 0,
    "valid_documents": 0,
    "invalid_documents": 0,
    "common_gaps": ["..."],
    "improvement_recommendations": ["..."]
}}"""

        return await self._call_and_parse(prompt)

    async def _generate_executive_brief(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        key_findings = payload.get("key_findings", [])
        overall_risk = payload.get("overall_risk", {})

        prompt = f"""Generate a 1-page executive brief for CISO/Audit Committee.

Key Findings:
{json.dumps(key_findings, indent=2)}

Overall Risk Posture:
{json.dumps(overall_risk, indent=2)}

Structure:
- Headline Risk Rating (e.g., "Elevated")
- Top 3 Critical Findings
- Business Impact Summary
- Recommended Actions (max 3)

Tone: Urgent but professional. Avoid jargon.

Output ONLY in JSON:
{{
    "brief_title": "Executive Audit Brief",
    "headline_rating": "Low|Moderate|Elevated|Critical",
    "top_findings": ["..."],
    "business_impact": "...",
    "recommended_actions": ["..."],
    "audience": "CISO, Audit Committee"
}}"""

        return await self._call_and_parse(prompt)

    async def _call_and_parse(self, prompt: str) -> Dict[str, Any]:
        raw_response = await self._call_ollama(prompt, max_tokens=2048)
        parsed = await self._parse_json_output(raw_response)
        return parsed