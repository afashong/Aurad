"""
Base document processor interface
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class ProcessedDocument:
    """Result of document processing"""
    content: str
    metadata: Dict[str, Any]
    sections: List[Dict[str, Any]] = field(default_factory=list)
    tables: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)
    success: bool = True
    error: Optional[str] = None


class BaseDocumentProcessor(ABC):
    """Base class for document processors"""

    SUPPORTED_EXTENSIONS: List[str] = []

    @abstractmethod
    def process(self, file_path: Path) -> ProcessedDocument:
        """
        Process a document file

        Args:
            file_path: Path to document file

        Returns:
            ProcessedDocument with extracted content and metadata
        """
        pass

    @abstractmethod
    def extract_metadata(self, file_path: Path) -> Dict[str, Any]:
        """
        Extract metadata from document

        Args:
            file_path: Path to document file

        Returns:
            Dictionary of metadata
        """
        pass

    def validate_file(self, file_path: Path) -> bool:
        """
        Validate if file can be processed

        Args:
            file_path: Path to file

        Returns:
            True if file is valid
        """
        if not file_path.exists():
            return False

        if not file_path.is_file():
            return False

        extension = file_path.suffix.lower()
        return extension in self.SUPPORTED_EXTENSIONS

    def get_file_size(self, file_path: Path) -> int:
        """
        Get file size in bytes

        Args:
            file_path: Path to file

        Returns:
            File size in bytes
        """
        return file_path.stat().st_size
