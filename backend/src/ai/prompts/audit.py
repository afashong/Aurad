"""
Audit-specific prompt templates and utilities
"""
from typing import Dict, List, Optional


class AuditPrompts:
    """Collection of audit-specific prompts"""

    @staticmethod
    def generate_finding_prompt(
        observation: str,
        audit_area: str,
        severity: Optional[str] = None
    ) -> str:
        """Generate prompt for drafting audit finding"""
        prompt = f"""Draft an audit finding for the following observation in the {audit_area} area.

OBSERVATION:
{observation}
"""
        if severity:
            prompt += f"\nSUGGESTED SEVERITY: {severity}\n"

        prompt += """
Please structure the finding using ECAP format:
- **Condition**: What was found/observed
- **Criteria**: What should be (cite specific policy, standard, or regulation)
- **Cause**: Root cause analysis
- **Effect/Risk**: Potential impact
- **Recommendation**: Specific, actionable remediation steps

Ensure the finding is:
1. Clear and specific
2. Supported by evidence
3. Professional in tone
4. Actionable
"""
        return prompt

    @staticmethod
    def generate_risk_assessment_prompt(
        area: str,
        controls: List[str],
        previous_findings: Optional[List[str]] = None
    ) -> str:
        """Generate prompt for risk assessment"""
        prompt = f"""Perform a risk assessment for {area}.

EXISTING CONTROLS:
"""
        for i, control in enumerate(controls, 1):
            prompt += f"{i}. {control}\n"

        if previous_findings:
            prompt += "\nPREVIOUS AUDIT FINDINGS:\n"
            for i, finding in enumerate(previous_findings, 1):
                prompt += f"{i}. {finding}\n"

        prompt += """
Please provide:
1. **Inherent Risk Assessment**
   - Impact level (High/Medium/Low)
   - Likelihood (High/Medium/Low)
   - Risk rating

2. **Control Effectiveness**
   - Assessment of each control
   - Gaps or weaknesses identified

3. **Residual Risk**
   - Risk after considering controls
   - Risk rating

4. **Recommendations**
   - Additional controls needed
   - Control improvements
   - Risk mitigation strategies

5. **Audit Priorities**
   - High-risk areas to focus on
   - Testing procedures to perform
"""
        return prompt

    @staticmethod
    def generate_compliance_check_prompt(
        standard: str,
        requirements: List[str],
        current_state: Optional[str] = None
    ) -> str:
        """Generate prompt for compliance checking"""
        prompt = f"""Review compliance with {standard}.

REQUIREMENTS TO CHECK:
"""
        for i, req in enumerate(requirements, 1):
            prompt += f"{i}. {req}\n"

        if current_state:
            prompt += f"\nCURRENT STATE:\n{current_state}\n"

        prompt += """
Please provide:
1. **Compliance Status** for each requirement
   - Compliant
   - Partially Compliant
   - Non-Compliant
   - Not Applicable

2. **Gap Analysis**
   - Specific gaps identified
   - Missing controls or documentation

3. **Risk Assessment**
   - Compliance risk level
   - Potential regulatory impact

4. **Remediation Plan**
   - Specific actions needed
   - Priority order
   - Implementation timeline suggestion

5. **Evidence Required**
   - Documentation needed to verify compliance
"""
        return prompt

    @staticmethod
    def generate_report_summary_prompt(
        audit_name: str,
        findings_summary: List[Dict[str, str]],
        scope: str
    ) -> str:
        """Generate prompt for executive summary"""
        prompt = f"""Generate an executive summary for {audit_name}.

AUDIT SCOPE:
{scope}

FINDINGS SUMMARY:
"""
        for finding in findings_summary:
            severity = finding.get('severity', 'N/A')
            title = finding.get('title', 'Untitled')
            prompt += f"- [{severity}] {title}\n"

        prompt += """
Please create a concise executive summary (2-3 paragraphs) that includes:

1. **Overall Assessment**
   - General conclusion about audit area
   - Control environment evaluation

2. **Key Findings**
   - Critical and high-priority issues
   - Number of findings by severity

3. **Primary Recommendations**
   - Most important actions needed
   - Overall risk level

4. **Management Response**
   - Acknowledgment of findings (if applicable)
   - Commitment to remediation

Keep it executive-level - concise, clear, and focused on business impact.
"""
        return prompt

    @staticmethod
    def generate_control_testing_prompt(
        control_description: str,
        control_objective: str,
        sample_size: int
    ) -> str:
        """Generate prompt for control testing guidance"""
        prompt = f"""Design testing procedures for the following control:

CONTROL DESCRIPTION:
{control_description}

CONTROL OBJECTIVE:
{control_objective}

SAMPLE SIZE: {sample_size}

Please provide:
1. **Test Procedures**
   - Specific steps to test control
   - What to look for
   - How to validate effectiveness

2. **Evidence to Collect**
   - Documentation required
   - System screenshots
   - Interview notes

3. **Success Criteria**
   - What indicates effective control
   - Acceptable error rate (if applicable)

4. **Potential Issues to Look For**
   - Common control failures
   - Red flags
   - Exception handling

5. **Test Documentation**
   - How to document results
   - Workpaper structure
"""
        return prompt

    @staticmethod
    def generate_remediation_plan_prompt(
        finding: str,
        root_cause: str,
        deadline: Optional[str] = None
    ) -> str:
        """Generate prompt for remediation planning"""
        prompt = f"""Develop a remediation plan for the following finding:

FINDING:
{finding}

ROOT CAUSE:
{root_cause}
"""
        if deadline:
            prompt += f"\nREMEDIATION DEADLINE: {deadline}\n"

        prompt += """
Please provide:
1. **Remediation Actions**
   - Specific steps to address finding
   - Short-term fixes
   - Long-term solutions

2. **Responsible Parties**
   - Who should own each action
   - Escalation path

3. **Timeline**
   - Immediate actions (0-30 days)
   - Short-term actions (1-3 months)
   - Long-term actions (3-6 months)

4. **Success Metrics**
   - How to measure remediation
   - Validation criteria

5. **Resources Needed**
   - Budget implications
   - Staffing requirements
   - Technology/tools needed

6. **Monitoring Plan**
   - How to track progress
   - Reporting frequency
"""
        return prompt


# Singleton instance
AUDIT_PROMPTS = AuditPrompts()
