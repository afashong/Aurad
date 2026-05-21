"""
Plain text and markdown processor
"""

from pathlib import Path
import logging

from .base import BaseDocumentProcessor, ProcessedDocument

logger = logging.getLogger(__name__)


class TextProcessor(BaseDocumentProcessor):
    """
    Processes plain text files (.txt, .md, .csv, etc.)

    Handles:
    - Plain text files
    - Markdown files
    - CSV files (as text)
    - Log files
    - Configuration files
    """

    SUPPORTED_EXTENSIONS = ['.txt', '.md', '.markdown', '.text', '.log', '.csv']

    def __init__(self, encoding: str = 'utf-8'):
        self.encoding = encoding

    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Extract text content from text file

        Args:
            file_path: Path to text file

        Returns:
            ProcessedDocument with content and metadata
        """
        self.validate_file(file_path)

        try:
            # Try different encodings
            encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']

            for encoding in encodings:
                try:
                    with open(file_path, 'r', encoding=encoding) as f:
                        content = f.read()

                    if content and len(content.strip()) > 0:
                        cleaned_text = self.clean_text(content)
                        metadata = self.extract_metadata(file_path)
                        metadata['encoding'] = encoding

                        return ProcessedDocument(
                            content=cleaned_text,
                            metadata=metadata,
                            success=True
                        )

                except UnicodeDecodeError:
                    continue

            # If all encodings fail
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Could not decode text file with any supported encoding: {file_path}"
            )

        except Exception as e:
            logger.error(f"Error processing text file {file_path}: {str(e)}")
            return ProcessedDocument(
                content="",
                metadata=self.extract_metadata(file_path),
                success=False,
                error=f"Failed to process text file: {str(e)}"
            )

    def extract_metadata(self, file_path: Path) -> dict:
        """Extract text file metadata"""
        metadata = super().extract_metadata(file_path)

        # Add text-specific metadata
        metadata['file_type'] = 'text'

        return metadata
