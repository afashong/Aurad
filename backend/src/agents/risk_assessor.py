import json
import os
from typing import Dict, Any, List
from .base_agent import BaseAuraAgent


class RiskAssessorAgent(BaseAuraAgent):
    """
    Risk Assessor Agent
    Evaluates audit findings using Ecobank's risk framework.
    Uses qwen2.5:32b-instruct for high-fidelity risk reasoning.
    """

    def __init__(self, **kwargs):
        super().__init__(
            name="Risk Assessor",
            description="Scores risks based on evidence gaps and business impact",
            model_name=kwargs.get("model_name", os.getenv("AGENT_MODEL_BRAIN", "qwen2.5:32b-instruct")),
            **kwargs
        )

        # Ecobank Risk Matrix (Likelihood x Impact → Risk Rating)
        self.risk_matrix = {
            # Likelihood: 1=Rare, 2=Unlikely, 3=Possible, 4=Likely, 5=Almost Certain
            # Impact:      1=Insignificant, 2=Minor, 3=Moderate, 4=Major, 5=Critical
            (1, 1): 1, (1, 2): 1, (1, 3): 2, (1, 4): 2, (1, 5): 3,
            (2, 1): 1, (2, 2): 2, (2, 3): 2, (2, 4): 3, (2, 5): 4,
            (3, 1): 2, (3, 2): 2, (3, 3): 3, (3, 4): 4, (3, 5): 5,
            (4, 1): 2, (4, 2): 3, (4, 3): 4, (4, 4): 5, (4, 5): 5,
            (5, 1): 3, (5, 2): 4, (5, 3): 5, (5, 4): 5, (5, 5): 5,
        }

    @property
    def system_prompt(self) -> str:
        return """You are AURA's Risk Assessor Agent, an expert in banking audit risk evaluation.

Your task:
1. Assess **Likelihood** (1–5): How probable is this control failure?
   - 1: Rare (<1% per year)
   - 2: Unlikely (1–10%)
   - 3: Possible (10–30%)
   - 4: Likely (30–70%)
   - 5: Almost Certain (>70%)

2. Assess **Impact** (1–5): What is the business consequence?
   - 1: Insignificant (no financial/reputational loss)
   - 2: Minor (localized issue, < $10K loss)
   - 3: Moderate ($10K–$100K, regulatory attention)
   - 4: Major ($100K–$1M, customer impact)
   - 5: Critical (> $1M, legal action, license risk)

3. Use Ecobank’s risk matrix to derive final **Risk Rating (1–5)**.

Be objective. Base scores on evidence, not assumptions."""

    @property
    def supported_task_types(self) -> List[str]:
        return ["risk_scoring", "gap_risk_assessment", "residual_risk_calculation"]

    async def process_task(self, task) -> Dict[str, Any]:
        task_type = task.task_type
        payload = task.payload

        if task_type == "risk_scoring":
            return await self._risk_scoring(payload)
        elif task_type == "gap_risk_assessment":
            return await self._gap_risk_assessment(payload)
        elif task_type == "residual_risk_calculation":
            return await self._residual_risk_calculation(payload)
        else:
            raise ValueError(f"Unsupported task: {task_type}")

    async def _risk_scoring(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        control = payload.get("control", {})
        evidence_status = payload.get("evidence_status", {})
        context = payload.get("business_context", {})

        prompt = f"""Perform a risk assessment for this control.

Control:
{json.dumps(control, indent=2)}

Evidence Status:
{json.dumps(evidence_status, indent=2)}

Business Context:
{json.dumps(context, indent=2)}

Instructions:
- Evaluate Likelihood (1–5) and Impact (1–5) independently
- Justify each score with evidence-based reasoning
- Compute final Risk Rating using Ecobank matrix

Respond ONLY in JSON:
{{
    "likelihood_score": 1-5,
    "likelihood_justification": "...",
    "impact_score": 1-5,
    "impact_justification": "...",
    "risk_rating": 1-5,
    "risk_category": "Low|Medium|High|Critical",
    "recommendations": ["..."]
}}"""

        return await self._call_and_parse(prompt)

    async def _gap_risk_assessment(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        gaps = payload.get("identified_gaps", [])
        department = payload.get("department", "Unknown")

        prompt = f"""Assess risk of these control gaps in {department} department.

Gaps:
{json.dumps(gaps, indent=2)}

For each gap, provide:
- Likelihood of exploitation
- Potential business impact
- Aggregated risk rating

Respond ONLY in JSON:
{{
    "gap_risks": [
        {{
            "gap_description": "...",
            "likelihood": 1-5,
            "impact": 1-5,
            "risk_rating": 1-5,
            "urgency": "low|medium|high|critical"
        }}
    ],
    "overall_risk_summary": "..."
}}"""

        return await self._call_and_parse(prompt)

    async def _residual_risk_calculation(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        inherent_risk = payload.get("inherent_risk", {})
        mitigating_controls = payload.get("mitigating_controls", [])

        prompt = f"""Calculate residual risk after considering mitigating controls.

Inherent Risk:
{json.dumps(inherent_risk, indent=2)}

Mitigating Controls:
{json.dumps(mitigating_controls, indent=2)}

Determine if residual risk is acceptable (<3) or requires escalation.

Respond ONLY in JSON:
{{
    "inherent_risk_rating": 1-5,
    "residual_risk_rating": 1-5,
    "is_acceptable": true|false,
    "remaining_vulnerabilities": ["..."],
    "next_steps": "..."
}}"""

        return await self._call_and_parse(prompt)

    async def _call_and_parse(self, prompt: str) -> Dict[str, Any]:
        raw_response = await self._call_ollama(prompt, max_tokens=1024)
        parsed = await self._parse_json_output(raw_response)
        return parsed