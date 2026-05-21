"""
Document processors for various file formats
"""
from .base import BaseDocumentProcessor, ProcessedDocument
from .pdf_processor import PDFProcessor
from .docx_processor import DOCXProcessor
from .text_processor import TextProcessor

__all__ = [
    'BaseDocumentProcessor',
    'ProcessedDocument',
    'PDFProcessor',
    'DOCXProcessor',
    'TextProcessor',
    'get_processor'
]


def get_processor(file_extension: str) -> BaseDocumentProcessor:
    """
    Get appropriate processor for file type

    Args:
        file_extension: File extension (e.g., '.pdf', '.docx', '.txt')

    Returns:
        Processor instance

    Raises:
        ValueError: If no processor found for extension
    """
    extension = file_extension.lower()

    if extension in PDFProcessor.SUPPORTED_EXTENSIONS:
        return PDFProcessor()
    elif extension in DOCXProcessor.SUPPORTED_EXTENSIONS:
        return DOCXProcessor()
    elif extension in TextProcessor.SUPPORTED_EXTENSIONS:
        return TextProcessor()
    else:
        raise ValueError(f"No processor available for {extension}")
