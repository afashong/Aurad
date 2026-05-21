"""
DOCX document processor using python-docx
Handles Word documents commonly used for audit reports
"""
from pathlib import Path
import re
from typing import Dict, Any, List
from .base import BaseDocumentProcessor, ProcessedDocument
import logging

logger = logging.getLogger(__name__)

try:
    from docx import Document
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import _Cell, Table
    from docx.text.paragraph import Paragraph
    PYTHON_DOCX_AVAILABLE = True
except ImportError:
    PYTHON_DOCX_AVAILABLE = False
    logger.warning("python-docx not installed. DOCX processing will be unavailable.")


class DOCXProcessor(BaseDocumentProcessor):
    """Process DOCX (Word) documents"""

    SUPPORTED_EXTENSIONS = ['.docx']

    def __init__(self):
        """Initialize DOCX processor"""
        if not PYTHON_DOCX_AVAILABLE:
            raise ImportError(
                "python-docx is required for DOCX processing. "
                "Install with: pip install python-docx"
            )

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process DOCX document

        Args:
            file_path: Path to DOCX file

        Returns:
            ProcessedDocument with extracted content
        """
        try:
            if not self.validate_file(file_path):
                return ProcessedDocument(
                    content="",
                    metadata={},
                    success=False,
                    error=f"Invalid DOCX file: {file_path}"
                )

            doc = Document(file_path)

            content_parts = []
            sections = []
            tables = []

            # Process document elements in order
            for element in doc.element.body:
                if isinstance(element, CT_P):
                    # Paragraph
                    para = Paragraph(element, doc)
                    text = para.text.strip()

                    if text:
                        content_parts.append(text)

                        # Check if it's a heading
                        if para.style.name.startswith('Heading'):
                            level = self._get_heading_level(para.style.name)
                            sections.append({
                                "title": text,
                                "level": level,
                                "style": para.style.name
                            })

                elif isinstance(element, CT_Tbl):
                    # Table
                    table = Table(element, doc)
                    table_data = self._extract_table_data(table)
                    tables.append(table_data)

                    # Add table to content as markdown-style
                    table_text = self._format_table_as_text(table_data)
                    content_parts.append(table_text)

            # Combine all content
            full_content = "\n\n".join(content_parts)

            # Clean the content
            full_content = self._clean_text(full_content)

            return ProcessedDocument(
                content=full_content,
                metadata=self.extract_metadata(file_path),
                sections=sections,
                tables=tables,
                success=True
            )

        except Exception as e:
            logger.error(f"Error processing DOCX {file_path}: {e}")
            return ProcessedDocument(
                content="",
                metadata={},
                success=False,
                error=str(e)
            )

    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract DOCX metadata

        Args:
            file_path: Path to DOCX file

        Returns:
            Dictionary of metadata
        """
        try:
            doc = Document(file_path)
            core_props = doc.core_properties

            metadata = {
                "filename": file_path.name,
                "title": core_props.title or file_path.stem,
                "author": core_props.author or "Unknown",
                "subject": core_props.subject or "",
                "keywords": core_props.keywords or "",
                "comments": core_props.comments or "",
                "created": str(core_props.created) if core_props.created else "",
                "modified": str(core_props.modified) if core_props.modified else "",
                "last_modified_by": core_props.last_modified_by or "",
                "revision": core_props.revision or 0,
                "paragraphs": len(doc.paragraphs),
                "tables": len(doc.tables),
                "sections": len(doc.sections),
                "file_size": self.get_file_size(file_path),
                "format": "docx"
            }

            return metadata

        except Exception as e:
            logger.error(f"Error extracting DOCX metadata: {e}")
            return {
                "filename": file_path.name,
                "format": "docx",
                "error": str(e)
            }

    def _extract_table_data(self, table: Table) -> Dict[str, Any]:
        """
        Extract data from table

        Args:
            table: python-docx Table object

        Returns:
            Dictionary with table data
        """
        rows_data = []

        for row in table.rows:
            row_data = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                row_data.append(cell_text)
            rows_data.append(row_data)

        # Try to identify headers (usually first row)
        headers = rows_data[0] if rows_data else []
        data_rows = rows_data[1:] if len(rows_data) > 1 else []

        return {
            "headers": headers,
            "rows": data_rows,
            "row_count": len(data_rows),
            "col_count": len(headers) if headers else 0,
            "data": rows_data
        }

    def _format_table_as_text(self, table_data: Dict[str, Any]) -> str:
        """
        Format table data as text for content

        Args:
            table_data: Table data dictionary

        Returns:
            Formatted table text
        """
        lines = []

        # Add headers
        if table_data.get("headers"):
            lines.append(" | ".join(table_data["headers"]))
            lines.append("-" * 50)

        # Add rows
        for row in table_data.get("rows", []):
            lines.append(" | ".join(row))

        return "\n".join(lines)

    def _get_heading_level(self, style_name: str) -> int:
        """
        Extract heading level from style name

        Args:
            style_name: Style name (e.g., 'Heading 1', 'Heading 2')

        Returns:
            Heading level (1-9)
        """
        # Extract number from "Heading X"
        match = re.search(r'Heading\s+(\d+)', style_name)
        if match:
            return int(match.group(1))

        # Default to level 1 for any heading
        return 1

    def _clean_text(self, text: str) -> str:
        """
        Clean extracted text

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)

        # Remove zero-width spaces and other invisible characters
        text = re.sub(r'[\u200b-\u200d\ufeff]', '', text)

        # Remove form feed characters
        text = text.replace('\f', '\n\n')

        return text.strip()

    def extract_comments(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Extract comments from DOCX

        Args:
            file_path: Path to DOCX file

        Returns:
            List of comment dictionaries
        """
        comments = []

        try:
            doc = Document(file_path)

            # Access comments if available
            # Note: python-docx doesn't fully support comments, this is a placeholder
            # for when/if full comment support is added

            # For now, return empty list
            # In production, you might use python-docx-template or lxml directly

        except Exception as e:
            logger.warning(f"Error extracting comments: {e}")

        return comments

    def extract_hyperlinks(self, file_path: Path) -> List[Dict[str, Any]]:
        """
        Extract hyperlinks from DOCX

        Args:
            file_path: Path to DOCX file

        Returns:
            List of hyperlink dictionaries
        """
        hyperlinks = []

        try:
            doc = Document(file_path)

            for para in doc.paragraphs:
                for run in para.runs:
                    # Check if run has hyperlink
                    if run.element.rPr is not None:
                        # This is a simplified check
                        # Full hyperlink extraction requires lxml parsing
                        pass

        except Exception as e:
            logger.warning(f"Error extracting hyperlinks: {e}")

        return hyperlinks
