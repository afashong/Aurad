"""
PDF document processor using PyMuPDF (fitz)
Handles complex PDFs including scanned audit reports
"""
from pathlib import Path
import re
from typing import Dict, Any, List
from .base import BaseDocumentProcessor, ProcessedDocument
import logging

logger = logging.getLogger(__name__)

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logger.warning("PyMuPDF not installed. PDF processing will be limited.")


class PDFProcessor(BaseDocumentProcessor):
    """Process PDF documents including scanned audit reports"""

    SUPPORTED_EXTENSIONS = ['.pdf']

    def __init__(self):
        """Initialize PDF processor"""
        if not PYMUPDF_AVAILABLE:
            raise ImportError(
                "PyMuPDF (fitz) is required for PDF processing. "
                "Install with: pip install pymupdf"
            )

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process PDF document

        Args:
            file_path: Path to PDF file

        Returns:
            ProcessedDocument with extracted content
        """
        try:
            if not self.validate_file(file_path):
                return ProcessedDocument(
                    content="",
                    metadata={},
                    success=False,
                    error=f"Invalid PDF file: {file_path}"
                )

            doc = fitz.open(file_path)

            content_parts = []
            sections = []
            tables = []
            images = []

            for page_num, page in enumerate(doc):
                # Extract text
                text = page.get_text("text")
                content_parts.append(text)

                # Try to identify sections (headers)
                sections.extend(self._extract_sections(page, page_num))

                # Extract tables
                page_tables = self._extract_tables(page, page_num)
                tables.extend(page_tables)

                # Extract images info
                page_images = self._extract_images(page, page_num)
                images.extend(page_images)

            doc.close()

            # Combine all text
            full_content = "\n\n".join(content_parts)

            # Clean the content
            full_content = self._clean_text(full_content)

            return ProcessedDocument(
                content=full_content,
                metadata=self.extract_metadata(file_path),
                sections=sections,
                tables=tables,
                images=images,
                success=True
            )

        except Exception as e:
            logger.error(f"Error processing PDF {file_path}: {e}")
            return ProcessedDocument(
                content="",
                metadata={},
                success=False,
                error=str(e)
            )

    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract PDF metadata

        Args:
            file_path: Path to PDF file

        Returns:
            Dictionary of metadata
        """
        try:
            doc = fitz.open(file_path)
            meta = doc.metadata

            metadata = {
                "filename": file_path.name,
                "title": meta.get("title", file_path.stem),
                "author": meta.get("author", "Unknown"),
                "subject": meta.get("subject", ""),
                "keywords": meta.get("keywords", ""),
                "creator": meta.get("creator", ""),
                "producer": meta.get("producer", ""),
                "created": meta.get("creationDate", ""),
                "modified": meta.get("modDate", ""),
                "pages": len(doc),
                "file_size": self.get_file_size(file_path),
                "format": "pdf"
            }

            doc.close()
            return metadata

        except Exception as e:
            logger.error(f"Error extracting PDF metadata: {e}")
            return {
                "filename": file_path.name,
                "format": "pdf",
                "error": str(e)
            }

    def _extract_sections(self, page, page_num: int) -> List[Dict[str, Any]]:
        """
        Extract section headers from page

        Args:
            page: PyMuPDF page object
            page_num: Page number (0-indexed)

        Returns:
            List of section dictionaries
        """
        sections = []

        try:
            blocks = page.get_text("dict")["blocks"]

            for block in blocks:
                if "lines" in block:
                    for line in block["lines"]:
                        for span in line["spans"]:
                            # Detect headers by font size
                            font_size = span.get("size", 0)
                            if font_size > 14:
                                text = span.get("text", "").strip()
                                if text and len(text) < 200:  # Reasonable header length
                                    sections.append({
                                        "title": text,
                                        "page": page_num + 1,
                                        "level": self._get_header_level(font_size),
                                        "font_size": font_size
                                    })

        except Exception as e:
            logger.warning(f"Error extracting sections from page {page_num}: {e}")

        return sections

    def _extract_tables(self, page, page_num: int) -> List[Dict[str, Any]]:
        """
        Extract tables from page

        Args:
            page: PyMuPDF page object
            page_num: Page number (0-indexed)

        Returns:
            List of table dictionaries
        """
        tables = []

        try:
            page_tables = page.find_tables()

            for idx, table in enumerate(page_tables):
                table_data = table.extract()

                # Convert to more structured format
                if table_data and len(table_data) > 0:
                    headers = table_data[0] if table_data else []
                    rows = table_data[1:] if len(table_data) > 1 else []

                    tables.append({
                        "page": page_num + 1,
                        "table_index": idx,
                        "headers": headers,
                        "rows": rows,
                        "row_count": len(rows),
                        "col_count": len(headers) if headers else 0,
                        "data": table_data  # Keep raw data too
                    })

        except Exception as e:
            logger.warning(f"Error extracting tables from page {page_num}: {e}")

        return tables

    def _extract_images(self, page, page_num: int) -> List[Dict[str, Any]]:
        """
        Extract image information from page

        Args:
            page: PyMuPDF page object
            page_num: Page number (0-indexed)

        Returns:
            List of image info dictionaries
        """
        images = []

        try:
            image_list = page.get_images()

            for idx, img in enumerate(image_list):
                xref = img[0]
                images.append({
                    "page": page_num + 1,
                    "image_index": idx,
                    "xref": xref,
                    "width": img[2] if len(img) > 2 else None,
                    "height": img[3] if len(img) > 3 else None
                })

        except Exception as e:
            logger.warning(f"Error extracting images from page {page_num}: {e}")

        return images

    def _get_header_level(self, font_size: float) -> int:
        """
        Determine header level from font size

        Args:
            font_size: Font size in points

        Returns:
            Header level (1-4)
        """
        if font_size >= 20:
            return 1
        elif font_size >= 16:
            return 2
        elif font_size >= 14:
            return 3
        return 4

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

        # Remove page numbers patterns
        text = re.sub(r'\n\s*\d+\s*\n', '\n', text)
        text = re.sub(r'\n\s*Page \d+\s*\n', '\n', text, flags=re.IGNORECASE)

        # Remove headers/footers (common patterns)
        text = re.sub(r'Page \d+ of \d+', '', text, flags=re.IGNORECASE)
        text = re.sub(r'Confidential|Internal Use Only|Draft', '', text, flags=re.IGNORECASE)

        # Remove form feed characters
        text = text.replace('\f', '\n\n')

        # Remove zero-width spaces and other invisible characters
        text = re.sub(r'[\u200b-\u200d\ufeff]', '', text)

        return text.strip()

    def extract_text_from_region(
        self,
        file_path: Path,
        page_num: int,
        rect: tuple
    ) -> str:
        """
        Extract text from specific region of page

        Args:
            file_path: Path to PDF file
            page_num: Page number (0-indexed)
            rect: Rectangle coordinates (x0, y0, x1, y1)

        Returns:
            Extracted text from region
        """
        try:
            doc = fitz.open(file_path)
            page = doc[page_num]
            text = page.get_text("text", clip=fitz.Rect(rect))
            doc.close()
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from region: {e}")
            return ""
