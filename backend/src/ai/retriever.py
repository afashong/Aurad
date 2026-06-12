"""
ChromaDB retriever for semantic search and document retrieval
"""
import os
import uuid
import chromadb
from typing import List, Dict, Optional, Any
import logging
from .embeddings import EmbeddingService
from .access_scope import normalise_chunk_metadata, normalise_metadata_list

# chromadb 0.5+ reads these from env rather than accepting a Settings object
# in the PersistentClient constructor.  Set them before the client is created.
os.environ.setdefault('ANONYMIZED_TELEMETRY', 'False')
os.environ.setdefault('ALLOW_RESET', 'True')

logger = logging.getLogger(__name__)


class ChromaRetriever:
    """Service for storing and retrieving documents using ChromaDB"""

    def __init__(
        self,
        collection_name: str = "audit_documents",
        persist_directory: str = "./chroma_db",
        embedding_service: Optional[EmbeddingService] = None
    ):
        """
        Initialize the ChromaDB retriever

        Args:
            collection_name: Name of the ChromaDB collection
            persist_directory: Directory to persist the database
            embedding_service: Optional embedding service instance
        """
        self.collection_name = collection_name
        self.embedding_service = embedding_service or EmbeddingService()

        # Initialize ChromaDB client (0.5+ — no settings kwarg)
        self.client = chromadb.PersistentClient(path=persist_directory)

        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    async def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None,
        collection_name: Optional[str] = None,
    ) -> List[str]:
        """
        Add documents to the collection

        Args:
            documents: List of document texts
            metadatas: Optional metadata for each document
            ids: Optional IDs for each document

        Returns:
            List of document IDs
        """
        # Generate IDs if not provided
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in documents]

        # Generate embeddings
        embeddings = await self.embedding_service.embed_documents(documents)

        collection = self.collection
        if collection_name and collection_name != self.collection_name:
            collection = self.get_or_create_collection(collection_name)

        # Add to collection
        collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=normalise_metadata_list(metadatas, len(documents), collection_name or self.collection_name),
            ids=ids
        )

        return ids

    async def add_document(
        self,
        document: str,
        metadata: Optional[Dict[str, Any]] = None,
        doc_id: Optional[str] = None
    ) -> str:
        """
        Add a single document to the collection

        Args:
            document: Document text
            metadata: Optional metadata
            doc_id: Optional document ID

        Returns:
            Document ID
        """
        doc_id = doc_id or str(uuid.uuid4())
        embedding = await self.embedding_service.embed_text(document)

        self.collection.add(
            documents=[document],
            embeddings=[embedding],
            metadatas=[normalise_chunk_metadata(metadata, self.collection_name)],
            ids=[doc_id]
        )

        return doc_id

    async def search(
        self,
        query: str,
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Search for documents similar to the query

        Args:
            query: Search query
            n_results: Number of results to return
            where: Optional metadata filter
            where_document: Optional document content filter

        Returns:
            Dictionary containing ids, documents, metadatas, and distances
        """
        # Generate query embedding
        query_embedding = await self.embedding_service.embed_query(query)

        # Search in collection
        results = self.collection.query(
            query_embeddings=[query_embedding],
            n_results=n_results,
            where=where,
            where_document=where_document
        )

        return {
            "ids": results["ids"][0] if results["ids"] else [],
            "documents": results["documents"][0] if results["documents"] else [],
            "metadatas": results["metadatas"][0] if results["metadatas"] else [],
            "distances": results["distances"][0] if results["distances"] else []
        }

    async def get_relevant_documents(
        self,
        query: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Get relevant documents with similarity filtering

        Args:
            query: Search query
            n_results: Maximum number of results
            similarity_threshold: Minimum similarity score (0-1)
            filters: Optional metadata filters

        Returns:
            List of relevant documents with metadata
        """
        results = await self.search(query, n_results, where=filters)

        relevant_docs = []
        for i, distance in enumerate(results["distances"]):
            # Convert distance to similarity (ChromaDB uses cosine distance)
            similarity = 1 - distance

            if similarity >= similarity_threshold:
                relevant_docs.append({
                    "id": results["ids"][i],
                    "content": results["documents"][i],
                    "metadata": results["metadatas"][i],
                    "similarity": similarity,
                    "score": similarity,  # Alias for consistency
                    "collection": self.collection_name
                })

        return relevant_docs

    def delete_document(self, doc_id: str):
        """
        Delete a document from the collection

        Args:
            doc_id: Document ID to delete
        """
        self.collection.delete(ids=[doc_id])

    def delete_documents(self, doc_ids: List[str]):
        """
        Delete multiple documents from the collection

        Args:
            doc_ids: List of document IDs to delete
        """
        self.collection.delete(ids=doc_ids)

    def get_collection_count(self) -> int:
        """
        Get the number of documents in the collection

        Returns:
            Number of documents
        """
        return self.collection.count()

    def reset_collection(self, collection_name: str | None = None):
        """Reset (clear) a named collection, or the default if name is omitted."""
        name = collection_name or self.collection_name
        self.client.delete_collection(name=name)
        col = self.client.get_or_create_collection(name=name, metadata={"hnsw:space": "cosine"})
        if name == self.collection_name:
            self.collection = col

    async def retrieve_from_multiple_collections(
        self,
        query: str,
        collection_names: List[str],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        min_score: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Retrieve relevant documents across multiple collections

        Args:
            query: Search query
            collection_names: List of collection names to search
            top_k: Number of results per collection
            filters: Optional metadata filters
            min_score: Minimum similarity score (0-1)

        Returns:
            List of relevant documents from all collections, sorted by score
        """
        query_embedding = await self.embedding_service.embed_query(query)
        all_results = []

        for collection_name in collection_names:
            try:
                # Get collection
                collection = self.client.get_collection(collection_name)

                # Query collection
                results = collection.query(
                    query_embeddings=[query_embedding],
                    n_results=top_k,
                    where=filters,
                    include=["documents", "metadatas", "distances"]
                )

                # Process results
                if results["documents"] and results["documents"][0]:
                    for i, doc in enumerate(results["documents"][0]):
                        distance = results["distances"][0][i]
                        similarity = 1 - distance  # Cosine distance to similarity

                        if similarity >= min_score:
                            all_results.append({
                                "id": results["ids"][0][i] if results.get("ids") else f"{collection_name}_{i}",
                                "content": doc,
                                "metadata": results["metadatas"][0][i] if results.get("metadatas") else {},
                                "similarity": similarity,
                                "score": similarity,
                                "collection": collection_name
                            })

            except Exception as e:
                logger.warning(f"Error querying collection {collection_name}: {e}")
                continue

        # Sort by score and return top results
        all_results.sort(key=lambda x: x["score"], reverse=True)
        return all_results[:top_k]

    def get_or_create_collection(self, collection_name: str):
        """
        Get or create a collection by name

        Args:
            collection_name: Name of the collection

        Returns:
            ChromaDB collection object
        """
        return self.client.get_or_create_collection(
            name=collection_name,
            metadata={"hnsw:space": "cosine"}
        )

    def list_collections(self) -> List[str]:
        """
        List all available collections

        Returns:
            List of collection names
        """
        collections = self.client.list_collections()
        return [col if isinstance(col, str) else col.name for col in collections]

    def get_collection_info(self, collection_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get information about a collection

        Args:
            collection_name: Name of collection (uses default if not provided)

        Returns:
            Dictionary with collection information
        """
        col_name = collection_name or self.collection_name
        try:
            collection = self.client.get_collection(col_name)
            return {
                "name": col_name,
                "count": collection.count(),
                "metadata": collection.metadata
            }
        except Exception as e:
            return {
                "name": col_name,
                "error": str(e)
            }

    async def close(self):
        """Close connections"""
        await self.embedding_service.close()
