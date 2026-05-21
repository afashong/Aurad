"""
Audit-aware text chunker
Specialized for audit reports and compliance documents
"""

from typing import List, Dict, Any, Optional
import re
import logging

logger = logging.getLogger(__name__)


class AuditChunker:
    """
    Intelligent chunker for audit reports and compliance documents

    Features:
    - Preserves findings as complete units
    - Handles multiple document types (audit_report, policy, control_matrix)
    - Maintains context for recommendations
    - Handles ECAP format structure
    - Table-aware chunking for control matrices
    """

    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        preserve_structure: bool = True
    ):
        """
        Initialize audit chunker

        Args:
            chunk_size: Target characters per chunk
            chunk_overlap: Overlapping characters between chunks
            preserve_structure: Keep findings and sections intact
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.preserve_structure = preserve_structure

        # Patterns for audit structure (ECAP format from processor)
        self.section_markers = [
            r'### \[([A-Z_]+)\] ###',  # Our structured markers
            r'^#{1,3}\s+(.+)$',  # Markdown headers
            r'^(?:\d+\.)+\s+([A-Z].+)$',  # Numbered sections
        ]

        self.finding_marker = r'## FINDING:.*'
        self.recommendation_marker = r'# RECOMMENDATION:'
        self.response_marker = r'# MANAGEMENT RESPONSE:'

        # Severity patterns
        self.severity_patterns = {
            'critical': r'\b(critical|severe)\b',
            'high': r'\b(high|major)\b',
            'medium': r'\b(medium|moderate)\b',
            'low': r'\b(low|minor)\b'
        }

    def chunk(
        self,
        content: str,
        sections: Optional[List[Dict[str, Any]]] = None,
        document_type: str = "general",
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Chunk content intelligently based on document type

        Args:
            content: Text content to chunk
            sections: Optional structured sections from processor
            document_type: Type of document (audit_report, policy, control_matrix, general)
            metadata: Base metadata for all chunks (for compatibility)
            chunk_size: Override default chunk size
            overlap: Override default overlap

        Returns:
            List of chunks with content, type, and index
        """
        if chunk_size:
            self.chunk_size = chunk_size
        if overlap:
            self.chunk_overlap = overlap

        # Route to appropriate chunking strategy
        if document_type == "audit_report" and self.preserve_structure:
            return self._chunk_audit_report(content, sections)
        elif document_type == "policy":
            return self._chunk_policy(content, sections)
        elif document_type == "control_matrix":
            return self._chunk_by_rows(content)
        else:
            return self._chunk_general(content)

    def _chunk_audit_report(
        self,
        content: str,
        sections: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        Chunk audit report preserving findings and recommendations

        Handles both structured (ECAP-processed) and unstructured reports
        """
        chunks = []

        # Check if content has ECAP structure markers
        has_structure = bool(re.search(r'### \[([A-Z_]+)\] ###', content))

        if has_structure:
            # Use structured approach
            return self._chunk_structured_audit(content)
        else:
            # Use finding-based approach
            return self._chunk_by_findings(content)

    def _chunk_structured_audit(self, content: str) -> List[Dict[str, Any]]:
        """Chunk audit report with ECAP structure markers"""
        chunks = []
        lines = content.split('\n')

        current_section = None
        current_chunk = []
        current_type = 'content'
        current_severity = None

        for line in lines:
            # Check for section marker
            section_match = re.match(r'### \[([A-Z_]+)\] ###', line)
            if section_match:
                # Save previous chunk
                if current_chunk:
                    chunk_text = '\n'.join(current_chunk).strip()
                    if chunk_text:
                        chunks.append({
                            'content': chunk_text,
                            'type': current_type,
                            'index': len(chunks),
                            'section': current_section or 'unknown'
                        })
                    current_chunk = []

                # Start new section
                current_section = section_match.group(1).lower()
                current_type = 'section_header'
                continue

            # Check for finding marker
            finding_match = re.match(r'## FINDING:(.*)', line)
            if finding_match:
                # Save previous chunk
                if current_chunk:
                    chunk_text = '\n'.join(current_chunk).strip()
                    if chunk_text:
                        chunks.append({
                            'content': chunk_text,
                            'type': current_type,
                            'index': len(chunks),
                            'section': current_section or 'unknown'
                        })
                    current_chunk = []

                # Extract severity
                severity_match = re.search(r'\[SEVERITY: ([A-Z]+)\]', line)
                current_severity = severity_match.group(1) if severity_match else None
                current_type = 'finding'
                continue

            # Check for recommendation/response markers
            if re.match(self.recommendation_marker, line):
                current_type = 'recommendation'
                continue
            if re.match(self.response_marker, line):
                current_type = 'management_response'
                continue

            # Add line to current chunk
            current_chunk.append(line)

            # Check if chunk is too large
            chunk_text = '\n'.join(current_chunk)
            if len(chunk_text) > self.chunk_size * 1.5:
                # Only split if not preserving findings
                if not (self.preserve_structure and current_type in ['finding', 'recommendation']):
                    chunks.append({
                        'content': chunk_text.strip(),
                        'type': current_type,
                        'index': len(chunks),
                        'section': current_section or 'unknown',
                        **(({'severity': current_severity} if current_severity else {}))
                    })
                    current_chunk = []

        # Add final chunk
        if current_chunk:
            chunk_text = '\n'.join(current_chunk).strip()
            if chunk_text:
                chunks.append({
                    'content': chunk_text,
                    'type': current_type,
                    'index': len(chunks),
                    'section': current_section or 'unknown',
                    **(({'severity': current_severity} if current_severity else {}))
                })

        logger.info(f"Created {len(chunks)} structured audit chunks")
        return chunks

    def _chunk_by_findings(self, content: str) -> List[Dict[str, Any]]:
        """Chunk unstructured audit report by finding patterns"""
        chunks = []

        # Split by finding markers
        finding_pattern = r'(?i)(Finding|Observation)\s*#?\d*[:\s]+'
        parts = re.split(finding_pattern, content)

        current_chunk = ""
        chunk_type = "context"

        for i, part in enumerate(parts):
            # Check if this is a finding marker
            if re.match(r'(?i)(Finding|Observation)', part):
                chunk_type = "finding"
                continue

            if chunk_type == "finding":
                # This is finding content - keep together if reasonable
                if len(part) <= self.chunk_size * 1.5:
                    # Extract severity
                    severity = self._detect_severity(part)
                    chunks.append({
                        'content': part.strip(),
                        'type': 'finding',
                        'index': len(chunks),
                        **(({'severity': severity} if severity else {}))
                    })
                else:
                    # Split large finding
                    sub_chunks = self._chunk_general(part)
                    for sub in sub_chunks:
                        sub['type'] = 'finding'
                        sub['index'] = len(chunks)
                        chunks.append(sub)
                chunk_type = "context"
            else:
                current_chunk += part

                # Flush if chunk is large enough
                if len(current_chunk) >= self.chunk_size:
                    chunks.append({
                        'content': current_chunk.strip(),
                        'type': 'context',
                        'index': len(chunks)
                    })
                    # Keep overlap
                    current_chunk = current_chunk[-self.chunk_overlap:]

        # Flush remaining content
        if current_chunk.strip():
            chunks.append({
                'content': current_chunk.strip(),
                'type': 'context',
                'index': len(chunks)
            })

        logger.info(f"Created {len(chunks)} finding-based chunks")
        return chunks

    def _chunk_policy(
        self,
        content: str,
        sections: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """Chunk policy documents by numbered sections"""
        chunks = []

        # Split by numbered sections (e.g., "1.", "1.1", "2.3.4")
        section_pattern = r'\n(?=\d+\.[\d.]*\s+[A-Z])'
        parts = re.split(section_pattern, content)

        for part in parts:
            part = part.strip()
            if not part:
                continue

            if len(part) <= self.chunk_size:
                chunks.append({
                    'content': part,
                    'type': 'policy_section',
                    'index': len(chunks)
                })
            else:
                # Further split large sections
                sub_chunks = self._chunk_general(part)
                for sub in sub_chunks:
                    sub['type'] = 'policy_section'
                    sub['index'] = len(chunks)
                    chunks.append(sub)

        logger.info(f"Created {len(chunks)} policy section chunks")
        return chunks

    def _chunk_by_rows(self, content: str) -> List[Dict[str, Any]]:
        """Chunk tabular content (control matrices) row by row"""
        chunks = []
        lines = content.split('\n')

        current_chunk = ""
        for line in lines:
            if len(current_chunk) + len(line) <= self.chunk_size:
                current_chunk += line + "\n"
            else:
                if current_chunk.strip():
                    chunks.append({
                        'content': current_chunk.strip(),
                        'type': 'table_rows',
                        'index': len(chunks)
                    })
                current_chunk = line + "\n"

        if current_chunk.strip():
            chunks.append({
                'content': current_chunk.strip(),
                'type': 'table_rows',
                'index': len(chunks)
            })

        logger.info(f"Created {len(chunks)} table row chunks")
        return chunks

    def _chunk_general(self, content: str) -> List[Dict[str, Any]]:
        """General purpose chunking with overlap"""
        chunks = []
        start = 0

        while start < len(content):
            end = start + self.chunk_size
            chunk = content[start:end]

            # Try to break at sentence boundary
            if end < len(content):
                # Look for sentence ending
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)

                if break_point > self.chunk_size // 2:
                    chunk = chunk[:break_point + 1]
                    end = start + break_point + 1

            chunks.append({
                'content': chunk.strip(),
                'type': 'general',
                'index': len(chunks)
            })

            start = end - self.chunk_overlap

        logger.info(f"Created {len(chunks)} general chunks")
        return chunks

    def _detect_severity(self, text: str) -> Optional[str]:
        """Detect finding severity from text"""
        text_lower = text.lower()

        for severity, pattern in self.severity_patterns.items():
            if re.search(pattern, text_lower):
                return severity.upper()

        return None


# Alias for compatibility with DocumentIngestionPipeline
AuditAwareChunker = AuditChunker
