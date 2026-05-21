"""
Metadata extraction utilities for documents
"""

from pathlib import Path
from typing import Dict, Any, Optional, List
import re
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


class MetadataExtractor:
    """
    Extracts and enriches document metadata

    Capabilities:
    - File system metadata
    - Content-based metadata
    - Audit-specific metadata
    - Compliance framework detection
    - Entity extraction (dates, codes, standards)
    """

    def __init__(self):
        # Patterns for entity extraction
        self.patterns = {
            'audit_code': r'AUD[-_]?\d{4}[-_]?\d{3,4}',
            'iso_standard': r'ISO[/\s-]?\d{5}(?:[-:]\d{4})?',
            'pci_reference': r'PCI[- ]?DSS[- ]?v?\d+\.\d+',
            'sox_reference': r'SOX[- ]?(?:Section[- ]?)?\d{3}',
            'date': r'\d{1,2}[/-]\d{1,2}[/-]\d{2,4}',
            'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
        }

        # Compliance frameworks
        self.frameworks = {
            'ISO 27001': ['iso 27001', 'iso27001', 'isms'],
            'PCI DSS': ['pci dss', 'pci-dss', 'payment card'],
            'SOX': ['sox', 'sarbanes', 'sarbanes-oxley'],
            'GDPR': ['gdpr', 'general data protection'],
            'HIPAA': ['hipaa', 'health insurance portability'],
            'NIST': ['nist', 'nist framework', 'nist csf'],
            'COBIT': ['cobit', 'control objectives'],
        }

        # Risk levels
        self.risk_keywords = {
            'critical': ['critical', 'severe', 'critical risk'],
            'high': ['high risk', 'significant', 'major'],
            'medium': ['medium risk', 'moderate'],
            'low': ['low risk', 'minor', 'minimal']
        }

    def extract(
        self,
        file_path: Path,
        content: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Extract comprehensive metadata from file and content

        Args:
            file_path: Path to the document
            content: Optional text content for content-based extraction

        Returns:
            Dictionary of metadata
        """
        metadata = {}

        # Extract file system metadata
        metadata.update(self._extract_file_metadata(file_path))

        # Extract filename-based metadata
        metadata.update(self._extract_filename_metadata(file_path))

        # If content provided, extract content-based metadata
        if content:
            metadata.update(self._extract_content_metadata(content))

        return metadata

    def _extract_file_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract metadata from file system"""
        stat = file_path.stat()

        return {
            'filename': file_path.name,
            'file_extension': file_path.suffix.lstrip('.'),
            'file_size_bytes': stat.st_size,
            'created_timestamp': stat.st_ctime,
            'modified_timestamp': stat.st_mtime,
            'created_date': datetime.fromtimestamp(stat.st_ctime).isoformat(),
            'modified_date': datetime.fromtimestamp(stat.st_mtime).isoformat(),
        }

    def _extract_filename_metadata(self, file_path: Path) -> Dict[str, Any]:
        """Extract metadata from filename patterns"""
        metadata = {}
        filename = file_path.name

        # Extract audit code
        audit_code = self._extract_pattern(filename, self.patterns['audit_code'])
        if audit_code:
            metadata['audit_code'] = audit_code[0].upper()

        # Extract year
        year_match = re.search(r'20\d{2}', filename)
        if year_match:
            metadata['year'] = int(year_match.group(0))

        # Detect document type from filename
        filename_lower = filename.lower()

        if any(word in filename_lower for word in ['audit', 'report']):
            metadata['document_category'] = 'audit_report'
        elif any(word in filename_lower for word in ['policy', 'procedure']):
            metadata['document_category'] = 'policy'
        elif any(word in filename_lower for word in ['evidence', 'proof']):
            metadata['document_category'] = 'evidence'
        elif any(word in filename_lower for word in ['control', 'framework']):
            metadata['document_category'] = 'control_framework'

        return metadata

    def _extract_content_metadata(self, content: str) -> Dict[str, Any]:
        """Extract metadata from document content"""
        metadata = {}

        # Limit content analysis to first 5000 chars for performance
        analysis_content = content[:5000] if len(content) > 5000 else content
        content_lower = analysis_content.lower()

        # Detect compliance frameworks
        detected_frameworks = []
        for framework, keywords in self.frameworks.items():
            if any(keyword in content_lower for keyword in keywords):
                detected_frameworks.append(framework)

        if detected_frameworks:
            metadata['compliance_frameworks'] = detected_frameworks

        # Extract standards references
        iso_standards = self._extract_pattern(content, self.patterns['iso_standard'])
        if iso_standards:
            metadata['iso_standards'] = list(set(iso_standards))

        pci_refs = self._extract_pattern(content, self.patterns['pci_reference'])
        if pci_refs:
            metadata['pci_references'] = list(set(pci_refs))

        sox_refs = self._extract_pattern(content, self.patterns['sox_reference'])
        if sox_refs:
            metadata['sox_references'] = list(set(sox_refs))

        # Detect risk level mentions
        risk_summary = {}
        for risk_level, keywords in self.risk_keywords.items():
            count = sum(content_lower.count(keyword) for keyword in keywords)
            if count > 0:
                risk_summary[risk_level] = count

        if risk_summary:
            metadata['risk_mentions'] = risk_summary
            # Determine primary risk level
            metadata['primary_risk_level'] = max(risk_summary, key=risk_summary.get)

        # Extract dates
        dates = self._extract_pattern(content, self.patterns['date'])
        if dates:
            metadata['mentioned_dates'] = list(set(dates[:10]))  # Limit to 10

        # Document length and structure
        metadata['content_length'] = len(content)
        metadata['word_count'] = len(content.split())
        metadata['line_count'] = content.count('\n') + 1

        # Check for structured sections (audit report indicators)
        if '### [' in content or '## FINDING:' in content:
            metadata['has_structured_format'] = True
            metadata['format_type'] = 'ECAP_structured'

        # Detect language (simple heuristic)
        metadata['language'] = 'en'  # Default to English

        return metadata

    def _extract_pattern(
        self,
        text: str,
        pattern: str,
        max_matches: int = 50
    ) -> List[str]:
        """
        Extract all matches for a pattern

        Args:
            text: Text to search
            pattern: Regex pattern
            max_matches: Maximum number of matches to return

        Returns:
            List of matched strings
        """
        try:
            matches = re.findall(pattern, text, re.IGNORECASE)
            return matches[:max_matches]
        except Exception as e:
            logger.warning(f"Pattern extraction failed: {str(e)}")
            return []

    def enrich_with_audit_context(
        self,
        metadata: Dict[str, Any],
        audit_id: Optional[str] = None,
        audit_type: Optional[str] = None,
        department: Optional[str] = None,
        auditor: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Enrich metadata with audit context

        Args:
            metadata: Existing metadata
            audit_id: Associated audit ID
            audit_type: Type of audit
            department: Department being audited
            auditor: Lead auditor

        Returns:
            Enriched metadata dictionary
        """
        enriched = metadata.copy()

        if audit_id:
            enriched['audit_id'] = audit_id

        if audit_type:
            enriched['audit_type'] = audit_type

        if department:
            enriched['department'] = department

        if auditor:
            enriched['auditor'] = auditor

        return enriched

    def extract_entities(self, content: str) -> Dict[str, List[str]]:
        """
        Extract named entities from content

        Args:
            content: Document content

        Returns:
            Dictionary of entity types and values
        """
        entities = {}

        for entity_type, pattern in self.patterns.items():
            matches = self._extract_pattern(content, pattern)
            if matches:
                entities[entity_type] = list(set(matches))

        return entities

    def calculate_document_hash(self, file_path: Path) -> str:
        """
        Calculate hash of document for deduplication

        Args:
            file_path: Path to document

        Returns:
            Hash string
        """
        import hashlib

        try:
            hash_obj = hashlib.sha256()

            with open(file_path, 'rb') as f:
                for chunk in iter(lambda: f.read(4096), b''):
                    hash_obj.update(chunk)

            return hash_obj.hexdigest()

        except Exception as e:
            logger.error(f"Failed to calculate hash: {str(e)}")
            return ''
