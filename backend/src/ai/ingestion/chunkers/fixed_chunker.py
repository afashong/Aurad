"""
Fixed-size text chunker with overlap
"""

from typing import List, Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class FixedChunker:
    """
    Chunks text into fixed-size pieces with configurable overlap

    Best for:
    - Uniform processing requirements
    - Simple document structure
    - Predictable chunk sizes for embeddings
    """

    def __init__(
        self,
        default_chunk_size: int = 1000,
        default_overlap: int = 200
    ):
        """
        Initialize fixed chunker

        Args:
            default_chunk_size: Default number of characters per chunk
            default_overlap: Default number of overlapping characters
        """
        self.default_chunk_size = default_chunk_size
        self.default_overlap = default_overlap

    async def chunk(
        self,
        text: str,
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: Optional[int] = None,
        overlap: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Chunk text into fixed-size pieces

        Args:
            text: Text to chunk
            metadata: Base metadata for all chunks
            chunk_size: Characters per chunk (overrides default)
            overlap: Overlapping characters (overrides default)

        Returns:
            List of chunk dictionaries with text and metadata
        """
        chunk_size = chunk_size or self.default_chunk_size
        overlap = overlap or self.default_overlap

        if overlap >= chunk_size:
            overlap = chunk_size // 4  # Ensure overlap is reasonable

        chunks = []
        start = 0
        text_length = len(text)

        while start < text_length:
            # Calculate end position
            end = start + chunk_size

            # Extract chunk
            chunk_text = text[start:end]

            # Try to break at sentence boundary if possible
            if end < text_length:
                chunk_text = self._adjust_boundary(chunk_text, text[end:end+100])

            # Skip empty chunks
            if chunk_text.strip():
                chunks.append({
                    'text': chunk_text.strip(),
                    'type': 'content',
                    'metadata': {
                        'chunk_method': 'fixed',
                        'chunk_size': len(chunk_text),
                        'start_position': start,
                        'end_position': start + len(chunk_text),
                        **(metadata or {})
                    }
                })

            # Move to next chunk with overlap
            start = end - overlap

            # Prevent infinite loop
            if start <= (end - overlap - chunk_size):
                start = end

        logger.info(f"Created {len(chunks)} fixed-size chunks")
        return chunks

    def _adjust_boundary(self, chunk: str, lookahead: str) -> str:
        """
        Adjust chunk boundary to break at sentence end if nearby

        Args:
            chunk: Current chunk text
            lookahead: Text after the chunk

        Returns:
            Adjusted chunk text
        """
        # Look for sentence endings in last 100 chars of chunk
        sentence_endings = ['. ', '! ', '? ', '.\n', '!\n', '?\n']

        # Check last portion of chunk
        last_chars = chunk[-100:] if len(chunk) > 100 else chunk

        # Find last sentence ending
        best_pos = -1
        for ending in sentence_endings:
            pos = last_chars.rfind(ending)
            if pos > best_pos:
                best_pos = pos

        # If found a good break point, use it
        if best_pos > len(last_chars) // 2:  # At least halfway through
            cut_point = len(chunk) - len(last_chars) + best_pos + 1
            return chunk[:cut_point]

        return chunk
