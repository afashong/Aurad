"""
PDF document processor using PyPDF2 and pdfplumber
"""

from pathlib import Path
from typing import List, Dict, Any
import logging

from .base import BaseDocumentProcessor, ProcessedDocument, ProcessingError

logger = logging.getLogger(__name__)


class PDFProcessor(BaseDocumentProcessor):
    """
    Processes PDF documents and extracts text content

    Uses pdfplumber as primary extractor with PyPDF2 fallback
    Handles:
    - Text-based PDFs
    - OCR-processed PDFs
    - Mixed content PDFs
    """

    SUPPORTED_EXTENSIONS = ['.pdf']

    def __init__(self):
        pass

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Extract text content from PDF

        Args:
            file_path: Path to PDF file

        Returns:
            ProcessedDocument with content and metadata

        Raises:
            ProcessingError: If PDF cannot be processed
        """
        self.validate_file(file_path)

        try:
            # Try pdfplumber first (better text extraction)
            text, tables = self._extract_with_pdfplumber(file_path)

            if not text or len(text.strip()) < 50:
                logger.warning("pdfplumber extracted minimal text, trying PyPDF2")
                text = self._extract_with_pypdf2(file_path)
                tables = []

            if not text or len(text.strip()) < 10:
                return ProcessedDocument(
                    content="",
                    metadata=self.extract_metadata(file_path),
                    success=False,
                    error=f"Could not extract meaningful text from PDF: {file_path}"
                )

            cleaned_text = self.clean_text(text)
            metadata = self.extract_metadata(file_path)

            return ProcessedDocument(
                content=cleaned_text,
                metadata=metadata,
                tables=tables,
                success=True
            )

        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {str(e)}")
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Failed to process PDF: {str(e)}"
            )

    def _extract_with_pdfplumber(self, file_path: Path) -> tuple[str, List[Dict[str, Any]]]:
        """Extract text using pdfplumber (preferred method)"""
        try:
            import pdfplumber

            text_parts = []
            all_tables = []

            with pdfplumber.open(file_path) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    # Extract text
                    page_text = page.extract_text()

                    if page_text:
                        # Add page marker
                        text_parts.append(f"\n--- Page {page_num} ---\n")
                        text_parts.append(page_text)

                        # Extract tables if present
                        tables = page.extract_tables()
                        if tables:
                            for table_idx, table in enumerate(tables, 1):
                                text_parts.append(f"\n[Table {table_idx}]\n")
                                formatted_table = self._format_table(table)
                                text_parts.append(formatted_table)

                                # Store structured table
                                all_tables.append({
                                    'page': page_num,
                                    'table_index': table_idx,
                                    'data': table,
                                    'text': formatted_table
                                })

            return '\n'.join(text_parts), all_tables

        except ImportError:
            logger.warning("pdfplumber not installed, falling back to PyPDF2")
            return "", []
        except Exception as e:
            logger.warning(f"pdfplumber extraction failed: {str(e)}")
            return "", []

    def _extract_with_pypdf2(self, file_path: Path) -> str:
        """Extract text using PyPDF2 (fallback method)"""
        try:
            import PyPDF2

            text_parts = []

            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                for page_num, page in enumerate(pdf_reader.pages, 1):
                    page_text = page.extract_text()

                    if page_text:
                        text_parts.append(f"\n--- Page {page_num} ---\n")
                        text_parts.append(page_text)

            return '\n'.join(text_parts)

        except ImportError:
            raise ProcessingError(
                "Neither pdfplumber nor PyPDF2 is installed. "
                "Install with: pip install pdfplumber PyPDF2"
            )
        except Exception as e:
            logger.error(f"PyPDF2 extraction failed: {str(e)}")
            return ""

    def _format_table(self, table: list) -> str:
        """Format extracted table as text"""
        if not table:
            return ""

        formatted_rows = []

        for row in table:
            # Filter out None values and join with |
            formatted_row = ' | '.join(
                str(cell) if cell is not None else ''
                for cell in row
            )
            formatted_rows.append(formatted_row)

        return '\n'.join(formatted_rows)

    def extract_metadata(self, file_path: Path) -> dict:
        """Extract PDF-specific metadata"""
        stat = file_path.stat()
        metadata = {
            'filename': file_path.name,
            'file_size': stat.st_size,
            'created_at': stat.st_ctime,
            'modified_at': stat.st_mtime,
            'extension': file_path.suffix.lstrip('.')
        }

        try:
            import PyPDF2

            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)

                # Add PDF-specific metadata
                metadata['page_count'] = len(pdf_reader.pages)

                # Extract PDF info if available
                if pdf_reader.metadata:
                    pdf_info = pdf_reader.metadata
                    metadata['pdf_title'] = pdf_info.get('/Title', '')
                    metadata['pdf_author'] = pdf_info.get('/Author', '')
                    metadata['pdf_subject'] = pdf_info.get('/Subject', '')
                    metadata['pdf_creator'] = pdf_info.get('/Creator', '')
                    metadata['pdf_producer'] = pdf_info.get('/Producer', '')

        except Exception as e:
            logger.warning(f"Could not extract PDF metadata: {str(e)}")

        return metadata
