"""
Embedding service for document vectorization
Supports both Ollama (remote) and sentence-transformers (local) backends
"""
import os
import httpx
from typing import List, Optional, Literal
import numpy as np
import logging

logger = logging.getLogger(__name__)


class EmbeddingService:
    """
    Flexible embedding service supporting multiple backends

    Backends:
    - 'ollama': Remote Ollama API (requires server running)
    - 'local': Local sentence-transformers (fully offline, faster for batch)
    """

    def __init__(
        self,
        backend: Literal["ollama", "local"] = "local",
        ollama_url: str = None,
        ollama_model: str = "nomic-embed-text",
        local_model: str = "all-MiniLM-L6-v2"
    ):
        """
        Initialize the embedding service

        Args:
            backend: Backend to use ('ollama' or 'local')
            ollama_url: URL of the Ollama API (if using ollama backend)
            ollama_model: Ollama embedding model (default: nomic-embed-text)
            local_model: sentence-transformers model (default: all-MiniLM-L6-v2)
        """
        self.backend = backend
        self.ollama_url = ollama_url or os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        self.ollama_model = ollama_model
        self.local_model_name = local_model

        if backend == "ollama":
            self.client = httpx.AsyncClient(timeout=60.0)
            self.dimension = None  # Will be set on first embedding
            logger.info(f"Initialized Ollama embedding service with model: {ollama_model}")
        else:
            # Defer model loading to first use — SentenceTransformer takes
            # 8–12 seconds to initialise and should not block worker startup.
            self._local_model = None
            self.dimension = None
            logger.info(
                "Local embedding service configured (model=%s, load deferred to first use)",
                local_model,
            )

    async def embed_text(self, text: str) -> List[float]:
        """
        Generate embedding for a single text

        Args:
            text: Text to embed

        Returns:
            List of floats representing the embedding vector
        """
        if self.backend == "ollama":
            return await self._embed_text_ollama(text)
        else:
            return self._embed_text_local(text)

    async def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        if self.backend == "ollama":
            return await self._embed_documents_ollama(texts)
        else:
            return self._embed_documents_local(texts)

    async def embed_query(self, query: str) -> List[float]:
        """
        Generate embedding for a search query

        Uses asymmetric search optimization for local backend

        Args:
            query: Query text to embed

        Returns:
            Embedding vector for the query
        """
        if self.backend == "ollama":
            return await self._embed_text_ollama(query)
        else:
            # Add query prefix for better asymmetric search
            return self._embed_text_local(f"query: {query}")

    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """
        Alias for embed_documents for compatibility

        Args:
            texts: List of texts to embed

        Returns:
            List of embedding vectors
        """
        return await self.embed_documents(texts)

    # Ollama backend methods
    async def _embed_text_ollama(self, text: str) -> List[float]:
        """Generate embedding using Ollama API"""
        try:
            response = await self.client.post(
                f"{self.ollama_url}/api/embeddings",
                json={
                    "model": self.ollama_model,
                    "prompt": text
                }
            )
            response.raise_for_status()
            result = response.json()
            embedding = result.get("embedding", [])

            # Set dimension on first call
            if self.dimension is None and embedding:
                self.dimension = len(embedding)

            return embedding
        except Exception as e:
            logger.error(f"Error generating Ollama embedding: {e}")
            raise

    async def _embed_documents_ollama(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings for multiple texts using Ollama"""
        # Ollama doesn't have native batch support, so we call sequentially
        embeddings = []
        for text in texts:
            embedding = await self._embed_text_ollama(text)
            embeddings.append(embedding)
        return embeddings

    # Local (sentence-transformers) backend methods

    def _get_local_model(self):
        """Load and cache the SentenceTransformer model on first call.

        Loading is deferred from __init__ so Celery workers and the Flask dev
        server start instantly even when the local embedding backend is
        configured.  The ~10 s load penalty is paid only on the first
        embedding request in each process.
        """
        if self._local_model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info("Loading sentence-transformers model: %s", self.local_model_name)
                self._local_model = SentenceTransformer(self.local_model_name)
                self.dimension = self._local_model.get_sentence_embedding_dimension()
                logger.info(
                    "sentence-transformers model loaded (dim=%d)", self.dimension
                )
            except ImportError:
                raise ImportError(
                    "sentence-transformers not installed. "
                    "Install with: pip install sentence-transformers"
                )
        return self._local_model

    def _embed_text_local(self, text: str) -> List[float]:
        """Generate embedding using local sentence-transformers"""
        try:
            embedding = self._get_local_model().encode(text, normalize_embeddings=True)
            return embedding.tolist()
        except Exception as e:
            logger.error(f"Error generating local embedding: {e}")
            raise

    def _embed_documents_local(self, texts: List[str]) -> List[List[float]]:
        """
        Generate embeddings for multiple texts using local model
        Uses efficient batch processing
        """
        try:
            embeddings = self._get_local_model().encode(
                texts,
                normalize_embeddings=True,
                batch_size=32,  # Process in batches for efficiency
                show_progress_bar=len(texts) > 100  # Show progress for large batches
            )
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Error generating local embeddings: {e}")
            raise

    def cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors

        Args:
            vec1: First vector
            vec2: Second vector

        Returns:
            Cosine similarity score
        """
        v1 = np.array(vec1)
        v2 = np.array(vec2)

        # Handle normalized vectors (common with local backend)
        norm1 = np.linalg.norm(v1)
        norm2 = np.linalg.norm(v2)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(np.dot(v1, v2) / (norm1 * norm2))

    def get_dimension(self) -> Optional[int]:
        """
        Get the embedding dimension

        Returns:
            Embedding dimension or None if not yet determined
        """
        return self.dimension

    async def close(self):
        """Close connections and cleanup resources"""
        if self.backend == "ollama" and hasattr(self, 'client'):
            await self.client.aclose()


# Convenience factory functions
def create_ollama_embeddings(
    url: str = None,
    model: str = "nomic-embed-text"
) -> EmbeddingService:
    """
    Create an Ollama-based embedding service

    Args:
        url: Ollama server URL
        model: Embedding model name

    Returns:
        EmbeddingService configured for Ollama
    """
    return EmbeddingService(
        backend="ollama",
        ollama_url=url,
        ollama_model=model
    )


def create_local_embeddings(
    model: str = "all-MiniLM-L6-v2"
) -> EmbeddingService:
    """
    Create a local sentence-transformers embedding service

    Popular models:
    - 'all-MiniLM-L6-v2': Fast, 384 dim, good quality (default)
    - 'all-mpnet-base-v2': Slower, 768 dim, best quality
    - 'paraphrase-multilingual-MiniLM-L12-v2': Multilingual support

    Args:
        model: sentence-transformers model name

    Returns:
        EmbeddingService configured for local inference
    """
    return EmbeddingService(
        backend="local",
        local_model=model
    )
