"""
Enterprise-grade Audit Report Processor
Handles structured extraction from formal audit documents:
- ISO 27001 Statements of Applicability (SoA)
- PCI DSS Reports on Compliance (RoC)
- Internal audit findings reports
- SWIFT CSP assessment reports
- ECAP format audit reports
"""

from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime
import re
import logging

from .base import BaseDocumentProcessor, ProcessedDocument
from .pdf_processor import PDFProcessor
from .docx_processor import DOCXProcessor

logger = logging.getLogger(__name__)


class AuditReportProcessor(BaseDocumentProcessor):
    """
    Specialized processor for formal audit and compliance reports.

    Extracts:
    - Executive summary
    - Control findings with severity
    - Evidence references
    - Risk ratings
    - Recommendations
    - Compliance status per control

    Optimized for banking audit report formats and ECAP structure.
    """

    SUPPORTED_EXTENSIONS = ['.pdf', '.docx', '.doc', '.txt']

    def __init__(self, extract_evidence_refs: bool = True, include_raw_sections: bool = False):
        self.extract_evidence_refs = extract_evidence_refs
        self.include_raw_sections = include_raw_sections
        self.pdf_processor = PDFProcessor()
        self.docx_processor = DOCXProcessor()

        # ECAP section patterns (for ECAP-formatted reports)
        self.ecap_section_patterns = {
            'executive_summary': [
                r'executive summary',
                r'summary',
                r'^1\.\s*executive summary'
            ],
            'background': [
                r'background',
                r'introduction',
                r'^2\.\s*background'
            ],
            'scope': [
                r'scope and methodology',
                r'audit scope',
                r'scope',
                r'^3\.\s*scope'
            ],
            'findings': [
                r'findings and recommendations',
                r'audit findings',
                r'findings',
                r'^4\.\s*findings'
            ],
            'conclusion': [
                r'conclusion',
                r'overall opinion',
                r'^5\.\s*conclusion'
            ],
            'appendix': [
                r'appendix',
                r'appendices',
                r'attachments'
            ]
        }

        # Severity patterns
        self.severity_patterns = {
            'critical': r'\b(critical|severe|major breach)\b',
            'high': r'\b(high|major|significant|serious)\b',
            'medium': r'\b(medium|moderate|minor)\b',
            'low': r'\b(low|cosmetic|informational)\b'
        }

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process an audit report and extract structured findings.

        Returns enriched ProcessedDocument with:
        - findings: list of structured findings
        - controls: control-to-status mapping
        - executive_summary: key takeaways
        """
        self.validate_file(file_path)

        try:
            # Extract raw text based on file type
            extension = file_path.suffix.lower()

            if extension == '.pdf':
                raw_doc = self.pdf_processor.process(file_path)
            elif extension in ['.docx', '.doc']:
                raw_doc = self.docx_processor.process(file_path)
            elif extension == '.txt':
                # Plain text fallback
                full_text = file_path.read_text(encoding='utf-8', errors='ignore')
                raw_doc = ProcessedDocument(
                    content=full_text,
                    metadata={"filename": file_path.name, "format": "text"},
                    success=True
                )
            else:
                return ProcessedDocument(
                    content="",
                    metadata=self.extract_metadata(file_path),
                    success=False,
                    error=f"Unsupported audit report format: {extension}"
                )

            if not raw_doc.success:
                return raw_doc

            full_text = raw_doc.content

            # Detect report type and format
            report_type = self._detect_report_type(full_text)
            is_ecap = self._is_ecap_format(full_text)

            # Parse structured findings
            findings = self._extract_findings(full_text)
            controls = self._extract_control_status(full_text, raw_doc.tables)
            exec_summary = self._extract_executive_summary(full_text)
            recommendations = self._extract_recommendations(full_text)

            # Structure content (apply ECAP markers if ECAP format)
            if is_ecap:
                structured_content = self._structure_ecap_report(full_text)
                sections = self._extract_ecap_sections(structured_content)
            else:
                structured_content = self._build_enriched_content(
                    exec_summary, findings, controls, recommendations
                )
                sections = raw_doc.sections if self.include_raw_sections else []

            # Build comprehensive metadata
            metadata = self.extract_metadata(file_path)
            metadata.update({
                **raw_doc.metadata,
                "audit_report_type": report_type,
                "is_ecap_format": is_ecap,
                "finding_count": len(findings),
                "critical_findings": sum(1 for f in findings if f.get("severity") == "critical"),
                "high_findings": sum(1 for f in findings if f.get("severity") == "high"),
                "medium_findings": sum(1 for f in findings if f.get("severity") == "medium"),
                "low_findings": sum(1 for f in findings if f.get("severity") == "low"),
                "control_count": len(controls),
                "processed_at": datetime.utcnow().isoformat()
            })

            return ProcessedDocument(
                content=structured_content,
                metadata=metadata,
                sections=sections,
                tables=raw_doc.tables,
                success=True
            )

        except Exception as e:
            logger.error(f"Error processing audit report {file_path}: {str(e)}")
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Failed to process audit report: {str(e)}"
            )

    def _is_ecap_format(self, text: str) -> bool:
        """Check if document follows ECAP format structure"""
        # Look for ECAP-specific markers or structure
        has_markers = bool(re.search(r'### \[([A-Z_]+)\] ###', text))
        has_finding_markers = bool(re.search(r'## FINDING:', text))

        # Check for typical ECAP sections in order
        has_structure = all([
            re.search(r'(?i)executive\s+summary', text[:2000]),
            re.search(r'(?i)findings?\s+(?:and\s+)?recommendations?', text),
            re.search(r'(?i)scope\s+(?:and\s+)?methodology', text)
        ])

        return has_markers or has_finding_markers or has_structure

    def _detect_report_type(self, text: str) -> str:
        """Detect the type of audit report"""
        text_lower = text.lower()

        if "statement of applicability" in text_lower or "soa" in text_lower:
            return "ISO27001_SOA"
        elif "report on compliance" in text_lower or "roc" in text_lower:
            return "PCIDSS_ROC"
        elif "swift customer security" in text_lower or "csp" in text_lower:
            return "SWIFT_CSP"
        elif "internal audit" in text_lower or "audit finding" in text_lower:
            return "INTERNAL_AUDIT"
        elif self._is_ecap_format(text):
            return "ECAP_AUDIT"
        else:
            return "GENERAL_AUDIT"

    def _extract_executive_summary(self, text: str) -> str:
        """Extract executive summary section"""
        patterns = [
            r"(?i)executive\s+summary[:\s]*([\s\S]*?)(?=\n\n[A-Z][^\n]{10,}\n|$)",
            r"(?i)summary\s+of\s+findings[:\s]*([\s\S]*?)(?=\n\n[A-Z][^\n]{10,}\n|$)",
            r"(?i)overview[:\s]*([\s\S]*?)(?=\n\n[A-Z][^\n]{10,}\n|$)"
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1).strip()

        # Fallback: first 500 chars if no clear section
        return text[:500].strip() + "..."

    def _extract_findings(self, text: str) -> List[Dict[str, Any]]:
        """Extract structured findings with severity and details"""
        findings = []

        # Common finding patterns in audit reports
        finding_patterns = [
            # ECAP format: "## FINDING:"
            r"(?i)## FINDING:(.*?)(?=\n## FINDING:|\n### \[|\Z)",

            # Pattern 1: "Finding 1: [Title]" followed by description
            r"(?i)(?:finding|observation|issue|deficiency)\s*(?:#?\d+)?[:\-\s]+([^\n]+)\n([\s\S]*?)(?=\n(?:finding|observation|issue|deficiency|\Z))",

            # Pattern 2: Numbered list with severity
            r"(?i)(\d+\.\s*(?:critical|high|medium|low)\s*[:\-]\s*[^\n]+)\n([\s\S]*?)(?=\n\d+\.|\Z)",
        ]

        for pattern in finding_patterns:
            matches = re.finditer(pattern, text)
            for match in matches:
                finding_text = match.group(0)
                title = match.group(1) if len(match.groups()) >= 1 else "Unknown Finding"
                description = match.group(2) if len(match.groups()) >= 2 else finding_text

                # Determine severity
                severity = self._determine_severity(finding_text)

                # Extract evidence references if enabled
                evidence_refs = []
                if self.extract_evidence_refs:
                    evidence_refs = self._extract_evidence_references(finding_text)

                findings.append({
                    "id": f"finding_{len(findings) + 1}",
                    "title": self._clean_title(title),
                    "description": description.strip(),
                    "severity": severity,
                    "evidence_references": evidence_refs,
                    "raw_text": finding_text.strip()
                })

        # Remove duplicates (by title similarity)
        unique_findings = []
        seen_titles = set()
        for finding in findings:
            title_key = re.sub(r'\W+', '', finding["title"].lower())
            if title_key not in seen_titles:
                seen_titles.add(title_key)
                unique_findings.append(finding)

        return unique_findings

    def _determine_severity(self, text: str) -> str:
        """Determine finding severity from text"""
        text_lower = text.lower()

        # Check for ECAP severity marker first
        severity_match = re.search(r'\[SEVERITY: ([A-Z]+)\]', text)
        if severity_match:
            return severity_match.group(1).lower()

        # Check patterns
        for severity, pattern in self.severity_patterns.items():
            if re.search(pattern, text_lower):
                return severity

        return "medium"  # Default assumption

    def _extract_evidence_references(self, text: str) -> List[str]:
        """Extract evidence file references from finding text"""
        evidence_patterns = [
            r"(?i)(?:see|ref(?:erence)?|evidence)[\s:]*([^\n,;]+(?:\.(?:pdf|docx?|xlsx?|jpg|png)))",
            r"(?i)(EV-\d{4}-\d{3,})",
            r"(?i)evidence\s+file[:\s]*([^\n,;]+)"
        ]

        references = []
        for pattern in evidence_patterns:
            matches = re.findall(pattern, text)
            references.extend(matches)

        return list(set(ref.strip() for ref in references if ref.strip()))

    def _extract_control_status(self, text: str, tables: List[Dict]) -> Dict[str, Any]:
        """Extract control compliance status from text and tables"""
        controls = {}

        # Try to extract from tables first (more reliable)
        for table in tables:
            table_text = table.get('text', '')
            if any(word in table_text.lower() for word in ['control', 'compliance', 'status']):
                # Parse table rows
                lines = table_text.split('\n')
                for line in lines[1:]:  # Skip header
                    # Look for control ID and status
                    control_match = re.search(
                        r'([A-Z]\.\d+\.\d+|[A-Z]\d+\.\d+|Req\s*\d+\.\d+)\s*\|?\s*(compliant|non[-\s]?compliant|not implemented|partially implemented)',
                        line,
                        re.IGNORECASE
                    )
                    if control_match:
                        control_id = control_match.group(1).strip()
                        status = control_match.group(2).strip().lower().replace("-", " ")
                        controls[control_id] = {"status": status, "source": "table"}

        # Fallback to text extraction
        if not controls:
            control_patterns = [
                r"(?i)([A-Z]\.\d+\.\d+|[A-Z]\d+\.\d+|Req\s*\d+\.\d+)\s*[:\-]\s*(compliant|non[-\s]?compliant|not implemented|partially implemented)",
                r"(?i)control\s+([A-Z]\.\d+\.\d+)\s+(is\s+)?(compliant|non[-\s]?compliant)"
            ]

            for pattern in control_patterns:
                matches = re.finditer(pattern, text)
                for match in matches:
                    control_id = match.group(1).strip()
                    status_group = 3 if len(match.groups()) >= 3 else 2
                    status = match.group(status_group).strip().lower().replace("-", " ")
                    controls[control_id] = {"status": status, "source": "text"}

        return controls

    def _extract_recommendations(self, text: str) -> List[str]:
        """Extract recommendations from the report"""
        recommendations = []

        # Find recommendations section
        rec_section_pattern = r"(?i)recommendations?[:\s]*([\s\S]*?)(?=\n\n[A-Z][^\n]{10,}\n|$)"
        match = re.search(rec_section_pattern, text)

        if match:
            rec_text = match.group(1)
            # Split by numbered list or bullet points
            rec_items = re.split(r'\n\s*\d+\.\s*|\n\s*[-•]\s*', rec_text)
            recommendations = [item.strip() for item in rec_items if item.strip()]
        else:
            # Fallback: look for individual recommendation statements
            rec_patterns = [
                r"(?i)recommend(?:ed|ation)[:\s]+([^\n.]+[.])",
                r"(?i)should\s+(?:be\s+)?(?:implemented|reviewed|updated)[^\n]*"
            ]
            for pattern in rec_patterns:
                matches = re.findall(pattern, text)
                recommendations.extend(matches)

        return recommendations[:10]  # Limit to top 10

    def _clean_title(self, title: str) -> str:
        """Clean and normalize finding titles"""
        # Remove leading numbers, colons, extra whitespace
        title = re.sub(r'^\d+\.\s*', '', title)
        title = re.sub(r'^[:\-\s]+', '', title)
        title = re.sub(r'\s+', ' ', title)
        return title.strip()

    def _structure_ecap_report(self, text: str) -> str:
        """Apply ECAP structure markers to the report"""
        lines = text.split('\n')
        structured_lines = []
        current_section = None

        for line in lines:
            line_lower = line.lower().strip()

            # Check for section headers
            detected_section = self._detect_ecap_section(line_lower)

            if detected_section:
                current_section = detected_section
                structured_lines.append(f"\n### [{detected_section.upper()}] ###")
                structured_lines.append(line)
                continue

            # Check for findings within findings section
            if current_section == 'findings':
                # Detect finding headers
                if self._is_finding_header(line):
                    severity = self._determine_severity(line)
                    severity_marker = f" [SEVERITY: {severity.upper()}]" if severity else ""
                    structured_lines.append(f"\n## FINDING:{severity_marker}")

                # Detect recommendation
                elif self._is_recommendation(line_lower):
                    structured_lines.append("\n# RECOMMENDATION:")

                # Detect management response
                elif self._is_management_response(line_lower):
                    structured_lines.append("\n# MANAGEMENT RESPONSE:")

            structured_lines.append(line)

        return '\n'.join(structured_lines)

    def _detect_ecap_section(self, line_lower: str) -> Optional[str]:
        """Detect which ECAP section a line belongs to"""
        for section_name, patterns in self.ecap_section_patterns.items():
            for pattern in patterns:
                if re.search(pattern, line_lower, re.IGNORECASE):
                    return section_name
        return None

    def _is_finding_header(self, line: str) -> bool:
        """Check if line is a finding header"""
        patterns = [
            r'^finding\s+\d+',
            r'^\d+\.\d+\s+finding',
            r'^observation\s+\d+',
            r'issue\s+\d+'
        ]

        line_lower = line.lower().strip()
        return any(re.match(pattern, line_lower) for pattern in patterns)

    def _is_recommendation(self, line_lower: str) -> bool:
        """Check if line introduces a recommendation"""
        patterns = [
            r'^recommendation:',
            r'^recommended action:',
            r'^we recommend',
            r'^management should'
        ]
        return any(re.search(pattern, line_lower) for pattern in patterns)

    def _is_management_response(self, line_lower: str) -> bool:
        """Check if line introduces management response"""
        patterns = [
            r'^management response:',
            r'^management action:',
            r'^agreed action:',
            r'^management comment:'
        ]
        return any(re.search(pattern, line_lower) for pattern in patterns)

    def _extract_ecap_sections(self, structured_text: str) -> List[Dict[str, Any]]:
        """Extract structured sections from ECAP-marked text"""
        sections = []
        current_section = None
        current_content = []

        for line in structured_text.split('\n'):
            # Check for section marker
            section_match = re.match(r'### \[([A-Z_]+)\] ###', line)
            if section_match:
                # Save previous section
                if current_section:
                    sections.append({
                        'type': current_section,
                        'content': '\n'.join(current_content).strip()
                    })

                # Start new section
                current_section = section_match.group(1).lower()
                current_content = []
                continue

            # Add to current section
            if current_section:
                current_content.append(line)

        # Add final section
        if current_section and current_content:
            sections.append({
                'type': current_section,
                'content': '\n'.join(current_content).strip()
            })

        return sections

    def _build_enriched_content(
        self,
        exec_summary: str,
        findings: List[Dict],
        controls: Dict,
        recommendations: List[str]
    ) -> str:
        """Build enriched narrative content for LLM processing"""
        content_parts = []

        if exec_summary:
            content_parts.append("EXECUTIVE SUMMARY:")
            content_parts.append(exec_summary)
            content_parts.append("\n")

        if findings:
            content_parts.append("FINDINGS:")
            for finding in findings:
                content_parts.append(f"\n{finding['severity'].upper()}: {finding['title']}")
                content_parts.append(f"{finding['description']}")
                if finding['evidence_references']:
                    content_parts.append(f"Evidence: {', '.join(finding['evidence_references'])}")

        if controls:
            content_parts.append("\nCONTROL STATUS:")
            for control_id, info in list(controls.items())[:10]:  # Limit for token efficiency
                content_parts.append(f"{control_id}: {info['status']}")

        if recommendations:
            content_parts.append("\nRECOMMENDATIONS:")
            for i, rec in enumerate(recommendations[:5], 1):
                content_parts.append(f"{i}. {rec}")

        return "\n".join(content_parts)

    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract audit-specific metadata"""
        metadata = super().extract_metadata(file_path)

        # Add audit-specific fields
        metadata.update({
            "document_type": "audit_report",
            "processing_version": "2.0",
            "processor": "AuditReportProcessor"
        })

        # Extract audit code from filename (common pattern: AUD-2024-001)
        audit_code_match = re.search(
            r'AUD-\d{4}-\d{3}',
            file_path.name,
            re.IGNORECASE
        )
        if audit_code_match:
            metadata['audit_code'] = audit_code_match.group(0).upper()

        # Try to extract year
        year_match = re.search(r'20\d{2}', file_path.name)
        if year_match:
            metadata['audit_year'] = int(year_match.group(0))

        return metadata
