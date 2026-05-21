"""
DOCX/DOC document processor using python-docx
"""

from pathlib import Path
from typing import List
import logging

from .base import BaseDocumentProcessor, ProcessedDocument

logger = logging.getLogger(__name__)


class DOCXProcessor(BaseDocumentProcessor):
    """
    Processes Microsoft Word documents (.docx, .doc)

    Extracts:
    - Paragraph text
    - Tables
    - Headers/Footers
    - Document properties
    """

    SUPPORTED_EXTENSIONS = ['.docx', '.doc']

    def __init__(self):
        pass

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Extract text content from Word document

        Args:
            file_path: Path to Word document

        Returns:
            ProcessedDocument with content and metadata

        Raises:
            ProcessingError: If document cannot be processed
        """
        self.validate_file(file_path)

        try:
            import docx

            doc = docx.Document(file_path)
            text_parts = []
            all_tables = []

            # Extract paragraphs
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    text_parts.append(paragraph.text)

            # Extract tables
            for table_idx, table in enumerate(doc.tables, 1):
                text_parts.append(f"\n[Table {table_idx}]")
                table_text = self._extract_table(table)
                if table_text:
                    text_parts.append(table_text)

                    # Store structured table
                    all_tables.append({
                        'table_index': table_idx,
                        'text': table_text,
                        'row_count': len(table.rows),
                        'col_count': len(table.columns) if hasattr(table, 'columns') else 0
                    })

            # Extract headers and footers
            for section in doc.sections:
                # Header
                if section.header:
                    header_text = self._extract_header_footer(section.header)
                    if header_text:
                        text_parts.insert(0, f"[Header]\n{header_text}\n")

                # Footer
                if section.footer:
                    footer_text = self._extract_header_footer(section.footer)
                    if footer_text:
                        text_parts.append(f"\n[Footer]\n{footer_text}")

            if not text_parts:
                return ProcessedDocument(
                    content="",
                    metadata=self.extract_metadata(file_path),
                    success=False,
                    error=f"No text content found in document: {file_path}"
                )

            full_text = '\n\n'.join(text_parts)
            cleaned_text = self.clean_text(full_text)
            metadata = self.extract_metadata(file_path)

            return ProcessedDocument(
                content=cleaned_text,
                metadata=metadata,
                tables=all_tables,
                success=True
            )

        except ImportError:
            return ProcessedDocument(
                content="",
                metadata={},
                success=False,
                error="python-docx is not installed. Install with: pip install python-docx"
            )
        except Exception as e:
            logger.error(f"Error processing DOCX {file_path}: {str(e)}")
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Failed to process Word document: {str(e)}"
            )

    def _extract_table(self, table) -> str:
        """Extract and format table content"""
        rows = []

        for row in table.rows:
            cells = []
            for cell in row.cells:
                cell_text = cell.text.strip()
                cells.append(cell_text if cell_text else '')

            if any(cells):  # Only add non-empty rows
                rows.append(' | '.join(cells))

        return '\n'.join(rows) if rows else ''

    def _extract_header_footer(self, header_footer) -> str:
        """Extract text from header or footer"""
        text_parts = []

        for paragraph in header_footer.paragraphs:
            if paragraph.text.strip():
                text_parts.append(paragraph.text)

        return '\n'.join(text_parts) if text_parts else ''

    def extract_metadata(self, file_path: Path) -> dict:
        """Extract Word document metadata"""
        metadata = super().extract_metadata(file_path)

        try:
            import docx

            doc = docx.Document(file_path)

            # Core properties
            core_props = doc.core_properties

            metadata['word_title'] = core_props.title or ''
            metadata['word_author'] = core_props.author or ''
            metadata['word_subject'] = core_props.subject or ''
            metadata['word_keywords'] = core_props.keywords or ''
            metadata['word_comments'] = core_props.comments or ''
            metadata['word_category'] = core_props.category or ''

            if core_props.created:
                metadata['word_created'] = str(core_props.created)
            if core_props.modified:
                metadata['word_modified'] = str(core_props.modified)
            if core_props.last_modified_by:
                metadata['word_last_modified_by'] = core_props.last_modified_by

            # Document statistics
            metadata['paragraph_count'] = len(doc.paragraphs)
            metadata['table_count'] = len(doc.tables)
            metadata['section_count'] = len(doc.sections)

        except Exception as e:
            logger.warning(f"Could not extract Word metadata: {str(e)}")

        return metadata

    def _extract_styles(self, doc) -> List[str]:
        """Extract paragraph styles used in document"""
        styles = set()

        for paragraph in doc.paragraphs:
            if paragraph.style and paragraph.style.name:
                styles.add(paragraph.style.name)

        return sorted(list(styles))
