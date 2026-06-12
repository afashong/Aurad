"""
Base document processor interface
All processors must implement this interface
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Any, Optional, List


@dataclass
class ProcessedDocument:
    """Result of document processing"""
    content: str
    metadata: Dict[str, Any]
    sections: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None


class BaseDocumentProcessor(ABC):
    """
    Base class for document processors

    Each processor handles a specific file format and extracts
    structured content for further processing.
    """

    SUPPORTED_EXTENSIONS: List[str] = []

    @abstractmethod
    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process a document and extract content

        Args:
            file_path: Path to the document file

        Returns:
            ProcessedDocument with content, metadata, and structure

        Raises:
            ProcessingError: If document cannot be processed
        """
        pass

    @abstractmethod
    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract document metadata

        Args:
            file_path: Path to the file

        Returns:
            Dictionary of metadata
        """
        pass

    def can_process(self, file_path: Path) -> bool:
        """
        Check if this processor can handle the file

        Args:
            file_path: Path to check

        Returns:
            True if file extension is supported
        """
        return file_path.suffix.lower() in self.SUPPORTED_EXTENSIONS

    def supports(self, file_extension: str) -> bool:
        """
        Check if this processor supports the given file extension

        Args:
            file_extension: File extension (e.g., 'pdf', 'docx')

        Returns:
            True if this processor can handle the file type
        """
        ext = file_extension if file_extension.startswith('.') else f'.{file_extension}'
        return ext.lower() in self.SUPPORTED_EXTENSIONS

    def validate_file(self, file_path: Path) -> bool:
        """
        Validate that the file exists and is readable

        Args:
            file_path: Path to validate

        Returns:
            True if file is valid

        Raises:
            FileNotFoundError: If file doesn't exist
            PermissionError: If file is not readable
        """
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        if not file_path.is_file():
            raise ValueError(f"Not a file: {file_path}")

        if not file_path.stat().st_size > 0:
            raise ValueError(f"File is empty: {file_path}")

        return True

    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract basic metadata from file

        Args:
            file_path: Path to the file

        Returns:
            Dictionary of metadata
        """
        stat = file_path.stat()

        return {
            'filename': file_path.name,
            'file_size': stat.st_size,
            'created_at': stat.st_ctime,
            'modified_at': stat.st_mtime,
            'extension': file_path.suffix.lstrip('.')
        }

    def clean_text(self, text: str) -> str:
        """
        Clean and normalize extracted text

        Args:
            text: Raw extracted text

        Returns:
            Cleaned text
        """
        # Remove excessive whitespace
        text = ' '.join(text.split())

        # Remove null bytes
        text = text.replace('\x00', '')

        # Normalize line breaks
        text = text.replace('\r\n', '\n').replace('\r', '\n')

        # Remove excessive newlines (more than 2)
        while '\n\n\n' in text:
            text = text.replace('\n\n\n', '\n\n')

        return text.strip()


class ProcessingError(Exception):
    """Custom exception for document processing errors"""
    pass


# Backward-compatible alias for modules that imported the original interface name.
DocumentProcessor = BaseDocumentProcessor
