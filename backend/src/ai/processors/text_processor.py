"""
Text document processor for plain text files
"""
from pathlib import Path
import re
from typing import Dict, Any, List
from .base import BaseDocumentProcessor, ProcessedDocument
import logging

logger = logging.getLogger(__name__)


class TextProcessor(BaseDocumentProcessor):
    """Process plain text documents"""

    SUPPORTED_EXTENSIONS = ['.txt', '.md', '.log', '.csv']

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process text document

        Args:
            file_path: Path to text file

        Returns:
            ProcessedDocument with extracted content
        """
        try:
            if not self.validate_file(file_path):
                return ProcessedDocument(
                    content="",
                    metadata={},
                    success=False,
                    error=f"Invalid text file: {file_path}"
                )

            # Try different encodings
            encodings = ['utf-8', 'latin-1', 'cp1252']
            content = None

            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue

            if content is None:
                return ProcessedDocument(
                    content="",
                    metadata={},
                    success=False,
                    error="Unable to decode file with supported encodings"
                )

            # Extract sections if markdown
            sections = []
            if file_path.suffix.lower() == '.md':
                sections = self._extract_markdown_sections(content)

            # Clean content
            content = self._clean_text(content)

            return ProcessedDocument(
                content=content,
                metadata=self.extract_metadata(file_path),
                sections=sections,
                success=True
            )

        except Exception as e:
            logger.error(f"Error processing text file {file_path}: {e}")
            return ProcessedDocument(
                content="",
                metadata={},
                success=False,
                error=str(e)
            )

    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract text file metadata

        Args:
            file_path: Path to text file

        Returns:
            Dictionary of metadata
        """
        try:
            stat = file_path.stat()

            metadata = {
                "filename": file_path.name,
                "title": file_path.stem,
                "format": file_path.suffix[1:],  # Remove the dot
                "file_size": stat.st_size,
                "created": str(stat.st_ctime),
                "modified": str(stat.st_mtime),
                "encoding": "utf-8"  # Assumption
            }

            # Count lines
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    line_count = sum(1 for _ in f)
                metadata["lines"] = line_count
            except Exception:
                pass

            return metadata

        except Exception as e:
            logger.error(f"Error extracting text metadata: {e}")
            return {
                "filename": file_path.name,
                "format": "text",
                "error": str(e)
            }

    def _extract_markdown_sections(self, content: str) -> List[Dict[str, Any]]:
        """
        Extract sections from markdown content

        Args:
            content: Markdown content

        Returns:
            List of section dictionaries
        """
        sections = []

        # Match markdown headers (# Header)
        header_pattern = r'^(#{1,6})\s+(.+)$'

        for match in re.finditer(header_pattern, content, re.MULTILINE):
            level = len(match.group(1))  # Number of # symbols
            title = match.group(2).strip()

            sections.append({
                "title": title,
                "level": level,
                "type": "markdown_header"
            })

        return sections

    def _clean_text(self, text: str) -> str:
        """
        Clean extracted text

        Args:
            text: Raw text

        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)

        # Remove zero-width spaces
        text = re.sub(r'[\u200b-\u200d\ufeff]', '', text)

        # Remove form feed characters
        text = text.replace('\f', '\n\n')

        return text.strip()
