"""
Semantic-aware text chunker
Groups text by semantic coherence rather than fixed size
"""

from typing import List, Dict, Any, Optional
import re
import logging

logger = logging.getLogger(__name__)


class SemanticChunker:
    """
    Chunks text based on semantic boundaries

    Uses natural breaks like:
    - Paragraphs
    - Section headers
    - Topic changes
    - Sentence boundaries

    Better for documents with clear structure
    """

    def __init__(
        self,
        min_chunk_size: int = 200,
        max_chunk_size: int = 1500,
        target_chunk_size: int = 1000
    ):
        """
        Initialize semantic chunker

        Args:
            min_chunk_size: Minimum characters per chunk
            max_chunk_size: Maximum characters per chunk
            target_chunk_size: Ideal chunk size to aim for
        """
        self.min_chunk_size = min_chunk_size
        self.max_chunk_size = max_chunk_size
        self.target_chunk_size = target_chunk_size

        # Patterns for detecting semantic boundaries
        self.section_header_pattern = re.compile(
            r'^(?:#{1,6}\s+|(?:\d+\.)+\s+|[A-Z][^.!?]*:)\s*$',
            re.MULTILINE
        )

    async def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Chunk text semantically

        Args:
            text: Text to chunk
            metadata: Base metadata for all chunks
            chunk_size: Target size (overrides default)
            overlap: Not used for semantic chunking

        Returns:
            List of chunk dictionaries with text and metadata
        """
        if chunk_size:
            self.target_chunk_size = chunk_size

        # Split into semantic units (paragraphs, sections)
        units = self._split_into_units(text)

        # Group units into chunks
        chunks = self._group_units(units)

        # Format output
        result = []
        for idx, chunk_text in enumerate(chunks):
            chunk_dict = {
                'text': chunk_text,
                'type': 'content',
                'metadata': {
                    'chunk_method': 'semantic',
                    'chunk_size': len(chunk_text),
                    **(metadata or {})
                }
            }
            result.append(chunk_dict)

        logger.info(f"Created {len(result)} semantic chunks")
        return result

    def _split_into_units(self, text: str) -> List[Dict[str, Any]]:
        """
        Split text into semantic units (paragraphs, sections)

        Args:
            text: Input text

        Returns:
            List of semantic units with type and content
        """
        units = []

        # Split by double newlines (paragraphs)
        sections = text.split('\n\n')

        for section in sections:
            section = section.strip()
            if not section:
                continue

            # Check if it's a header
            if self._is_header(section):
                units.append({
                    'type': 'header',
                    'content': section
                })
            else:
                # Regular paragraph
                units.append({
                    'type': 'paragraph',
                    'content': section
                })

        return units

    def _group_units(self, units: List[Dict[str, Any]]) -> List[str]:
        """
        Group semantic units into chunks

        Args:
            units: List of semantic units

        Returns:
            List of chunk texts
        """
        chunks = []
        current_chunk = []
        current_size = 0

        for unit in units:
            unit_content = unit['content']
            unit_size = len(unit_content)

            # If unit is too large, split it
            if unit_size > self.max_chunk_size:
                # Flush current chunk
                if current_chunk:
                    chunks.append('\n\n'.join(current_chunk))
                    current_chunk = []
                    current_size = 0

                # Split large unit by sentences
                split_chunks = self._split_large_unit(unit_content)
                chunks.extend(split_chunks)
                continue

            # Check if adding this unit exceeds target
            if current_size + unit_size > self.target_chunk_size and current_chunk:
                # If current chunk is too small, add this unit anyway
                if current_size < self.min_chunk_size:
                    current_chunk.append(unit_content)
                    current_size += unit_size
                else:
                    # Flush current chunk and start new one
                    chunks.append('\n\n'.join(current_chunk))
                    current_chunk = [unit_content]
                    current_size = unit_size
            else:
                # Add to current chunk
                current_chunk.append(unit_content)
                current_size += unit_size

                # If it's a header, keep it with next paragraph
                if unit['type'] == 'header':
                    continue

        # Add final chunk
        if current_chunk:
            chunks.append('\n\n'.join(current_chunk))

        return chunks

    def _split_large_unit(self, text: str) -> List[str]:
        """
        Split a unit that's too large into sentence-based chunks

        Args:
            text: Text to split

        Returns:
            List of smaller chunks
        """
        # Split by sentences
        sentences = self._split_sentences(text)

        chunks = []
        current_chunk = []
        current_size = 0

        for sentence in sentences:
            sentence_size = len(sentence)

            if current_size + sentence_size > self.target_chunk_size and current_chunk:
                chunks.append(' '.join(current_chunk))
                current_chunk = [sentence]
                current_size = sentence_size
            else:
                current_chunk.append(sentence)
                current_size += sentence_size

        if current_chunk:
            chunks.append(' '.join(current_chunk))

        return chunks

    def _split_sentences(self, text: str) -> List[str]:
        """
        Split text into sentences

        Args:
            text: Input text

        Returns:
            List of sentences
        """
        # Simple sentence splitter (can be improved with NLP)
        sentence_endings = re.compile(r'(?<=[.!?])\s+')
        sentences = sentence_endings.split(text)

        # Clean sentences
        sentences = [s.strip() for s in sentences if s.strip()]

        return sentences

    def _is_header(self, text: str) -> bool:
        """
        Check if text is likely a header

        Args:
            text: Text to check

        Returns:
            True if text appears to be a header
        """
        # Short text that ends with colon
        if len(text) < 100 and text.strip().endswith(':'):
            return True

        # Markdown header
        if text.startswith('#'):
            return True

        # Numbered section (1. Section Title)
        if re.match(r'^\d+\.(\d+\.)*\s+[A-Z]', text):
            return True

        # All caps (might be header)
        if text.isupper() and len(text) < 100:
            return True

        return False
