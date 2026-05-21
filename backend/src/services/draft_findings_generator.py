"""
AI Draft Findings Generator

Synthesizes evidence from multiple sources (Evidence Vault, PreRat, documents,
audit metadata) to generate draft audit findings in the standard 5C structure:
  - Criteria: What should be (policy, standard, regulation)
  - Condition: What actually is (observed state)
  - Cause: Why the gap exists
  - Consequence: Impact/risk of the gap
  - Recommendation: What should be done

The generator uses the LLM (Qwen Brain tier) to produce Ecobank-standard
language with technical accuracy consistent with international audit standards.
"""
import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

_FINDING_PROMPT = """\
You are a senior internal audit findings drafter for Ecobank Group. Your task is to \
generate professional, evidence-based audit findings in the standard 5C structure.

## Context
- **Audit:** {audit_name} ({audit_code})
- **Type:** {audit_type}
- **Department:** {department}
- **Risk Level:** {risk_level}
- **Scope:** {scope}

## Available Evidence

### PreRat Risk Insights
{prerat_risks}

### PreRat Recommendations
{prerat_recommendations}

### Document Analysis
{document_analysis}

### Evidence Items
{evidence_items}

### Existing Findings (for context, avoid duplication)
{existing_findings}

## Instructions

Generate between 1 and {max_findings} discrete findings based on the gaps and risks \
identified across the evidence above. Each finding must follow the 5C structure:

1. **Criteria** — The policy, standard, regulation, or control that defines what SHOULD be.
   Cite specific references (e.g., "ISO 27001:2022 Annex A.9.4.1", "PCI DSS v4.0 Requirement 7.2").

2. **Condition** — The actual observed state, based on evidence.
   State what was found during the audit, referencing specific documents or evidence.

3. **Cause** — Why the gap between Criteria and Condition exists.
   Root cause analysis: Is it a process gap, lack of training, system limitation, or governance failure?

4. **Consequence** — The impact or risk if the condition persists.
   Quantify where possible: financial impact, regulatory exposure, reputational risk, operational risk.

5. **Recommendation** — Specific, actionable remediation.
   Must be feasible, time-bound, and assigned to a responsible party.

## Output Format

Return ONLY a valid JSON array. Each element must have these exact fields:

[
  {{
    "title": "<concise finding title, max 80 chars>",
    "criteria": "<what should be, with specific citations>",
    "condition": "<what was observed, with evidence references>",
    "cause": "<root cause analysis>",
    "consequence": "<impact and risk assessment>",
    "recommendation": "<specific, actionable remediation>",
    "severity": "<critical|high|medium|low>",
    "category": "<control category, e.g. 'Access Control', 'Data Protection'>",
    "controlReference": "<primary control reference, e.g. 'ISO 27001 A.9.4'>"
  }}
]

## Tone & Style
- Use Ecobank Group Internal Audit standard language
- Be factual, objective, and precise
- Avoid speculation — every assertion must be backed by evidence
- Use active voice and clear, unambiguous language
- Severity must be justified by the consequence analysis

Return ONLY the JSON array. No preamble, no markdown fences, no explanation.
"""


def _extract_json_from_response(raw: str) -> list[dict]:
    """Extract JSON array from LLM response, handling markdown fences and preamble."""
    text = raw.strip()

    # Remove markdown fences
    if text.startswith('```'):
        text = text.split('```', 2)[1] if text.count('```') >= 2 else text
        if text.startswith('json'):
            text = text[4:]
        text = text.strip()

    # Find first [ ... ] block
    start = text.find('[')
    end = text.rfind(']')
    if start != -1 and end != -1 and end > start:
        text = text[start:end + 1]

    return json.loads(text)


def _call_llm_sync(prompt: str, model: str, ollama_url: str, timeout: int = 300) -> str:
    """Synchronous LLM call for finding generation."""
    import httpx
    resp = httpx.post(
        ollama_url,
        json={
            'model': model,
            'prompt': prompt,
            'stream': False,
            'options': {
                'num_predict': 4096,
                'temperature': 0.2,  # Low temperature for consistent, professional output
                'top_p': 0.9,
            },
        },
        timeout=timeout,
    )
    resp.raise_for_status()
    return resp.json().get('response', '').strip()


class DraftFindingsGenerator:
    """Generate AI-synthesized draft findings from multiple evidence sources."""

    @staticmethod
    def gather_context(audit_id: str) -> dict:
        """
        Gather all evidence and context for an audit from multiple sources.

        Returns a dict with all data needed for finding generation.
        """
        from ..models import db, Audit, Evidence, Document, PreRatSync, Finding

        audit = db.session.get(Audit, audit_id)
        if not audit:
            return {'error': 'Audit not found'}

        # PreRat data
        prerat_syncs = PreRatSync.query.filter_by(audit_id=audit_id).all()
        prerat_risks = []
        prerat_recommendations = []
        for ps in prerat_syncs:
            if ps.top_risks:
                prerat_risks.extend(ps.top_risks)
            if ps.recommendations:
                prerat_recommendations.extend(ps.recommendations)

        # Evidence items
        evidence_items = []
        evidence_list = Evidence.query.filter_by(
            audit_id=audit_id,
            status='approved',
        ).all()
        for ev in evidence_list:
            evidence_items.append({
                'title': ev.title,
                'type': ev.evidence_type,
                'description': ev.description,
                'source': ev.source,
                'confidenceScore': ev.confidence_score,
            })

        # Document analysis
        document_analysis = []
        docs = Document.query.filter_by(audit_id=audit_id, status='parsed').all()
        for doc in docs:
            meta = doc.doc_metadata or {}
            doc_analysis = {
                'filename': doc.original_filename,
                'type': doc.document_type,
                'classification': meta.get('classification', {}),
                'summary': meta.get('classification', {}).get('summary', ''),
            }
            document_analysis.append(doc_analysis)

        # Existing findings (to avoid duplication)
        existing_findings = []
        findings = Finding.query.filter_by(audit_id=audit_id).all()
        for f in findings:
            existing_findings.append({
                'title': f.title,
                'severity': f.severity,
                'category': f.category,
            })

        return {
            'audit': audit,
            'prerat_risks': prerat_risks,
            'prerat_recommendations': prerat_recommendations,
            'evidence_items': evidence_items,
            'document_analysis': document_analysis,
            'existing_findings': existing_findings,
        }

    @staticmethod
    def generate_draft_findings(
        audit_id: str,
        max_findings: int = 5,
    ) -> dict:
        """
        Generate AI draft findings for an audit.

        Synthesizes evidence from:
        - Evidence Vault (approved evidence items)
        - PreRat (risk insights and recommendations)
        - Document analysis (AI-classified documents)
        - Audit metadata (type, scope, risk level)

        Args:
            audit_id: The audit UUID
            max_findings: Maximum number of findings to generate (default 5)

        Returns:
            dict: { success, findings: [...], count, generatedAt, modelUsed }
        """
        import os

        context = DraftFindingsGenerator.gather_context(audit_id)
        if 'error' in context:
            return context

        audit = context['audit']

        # Build the prompt
        prompt = _FINDING_PROMPT.format(
            audit_name=audit.name,
            audit_code=audit.audit_code,
            audit_type=audit.audit_type,
            department=audit.department or 'N/A',
            risk_level=audit.risk_level or 'Not assessed',
            scope=audit.scope or 'Not specified',
            prerat_risks=json.dumps(context['prerat_risks'], indent=2) if context['prerat_risks'] else 'No PreRat risk data available',
            prerat_recommendations='\n'.join(f'- {r}' for r in context['prerat_recommendations']) if context['prerat_recommendations'] else 'No PreRat recommendations available',
            document_analysis=json.dumps(context['document_analysis'], indent=2) if context['document_analysis'] else 'No document analysis available',
            evidence_items=json.dumps(context['evidence_items'], indent=2) if context['evidence_items'] else 'No evidence items in Evidence Vault',
            existing_findings=json.dumps(context['existing_findings'], indent=2) if context['existing_findings'] else 'No existing findings',
            max_findings=max_findings,
        )

        # Call LLM
        model = os.getenv('AGENT_MODEL_BRAIN', 'qwen2.5:32b-instruct')
        base_url = os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        ollama_url = f"{base_url.rstrip('/')}/api/generate"

        try:
            raw_response = _call_llm_sync(prompt, model, ollama_url)
            draft_findings = _extract_json_from_response(raw_response)
        except Exception as llm_exc:
            logger.error('LLM call failed for draft findings: %s', llm_exc)
            return {
                'success': False,
                'error': f'AI finding generation failed: {str(llm_exc)}',
            }

        # Validate and sanitize each finding
        validated = []
        for f in draft_findings:
            if not isinstance(f, dict):
                continue

            # Ensure all 5C fields are present
            required_5c = ['criteria', 'condition', 'cause', 'consequence', 'recommendation']
            if not all(k in f for k in required_5c):
                continue

            if 'title' not in f:
                f['title'] = f.get('condition', 'Untitled finding')[:80]

            # Validate severity
            valid_severities = {'critical', 'high', 'medium', 'low'}
            if f.get('severity', '').lower() not in valid_severities:
                f['severity'] = 'medium'

            validated.append({
                'title': str(f['title'])[:255],
                'criteria': str(f['criteria']),
                'condition': str(f['condition']),
                'cause': str(f['cause']),
                'consequence': str(f['consequence']),
                'recommendation': str(f['recommendation']),
                'severity': f['severity'].lower(),
                'category': str(f.get('category', 'General'))[:100],
                'controlReference': str(f.get('controlReference', ''))[:100],
            })

        return {
            'success': True,
            'findings': validated,
            'count': len(validated),
            'generatedAt': datetime.utcnow().isoformat() + 'Z',
            'modelUsed': model,
        }

    @staticmethod
    def convert_to_finding_payload(draft: dict) -> dict:
        """
        Convert a single draft finding into the format expected by the
        Finding API (POST /api/findings).

        The 5C fields are embedded into the description field with clear
        section headers, and the title/category/severity are set directly.
        """
        # Build a structured description with 5C sections
        description = (
            f"**Criteria:** {draft.get('criteria', '')}\n\n"
            f"**Condition:** {draft.get('condition', '')}\n\n"
            f"**Cause:** {draft.get('cause', '')}\n\n"
            f"**Consequence:** {draft.get('consequence', '')}\n\n"
            f"**Recommendation:** {draft.get('recommendation', '')}"
        )

        return {
            'title': draft['title'],
            'description': description,
            'severity': draft['severity'],
            'category': draft.get('category'),
            'controlReference': draft.get('controlReference'),
            '_isDraft': True,  # Frontend flag for draft mode
            '_5c': {
                'criteria': draft.get('criteria'),
                'condition': draft.get('condition'),
                'cause': draft.get('cause'),
                'consequence': draft.get('consequence'),
                'recommendation': draft.get('recommendation'),
            },
        }
