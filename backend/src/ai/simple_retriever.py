"""
Simplified vector retriever with no external dependencies
Perfect for airgapped environments where ChromaDB cannot be installed
Uses only Python standard library + numpy
"""
import json
import os
import uuid
from typing import List, Dict, Optional, Any
import math


class SimpleVectorStore:
    """
    Lightweight vector store using cosine similarity
    No external dependencies beyond numpy
    """

    def __init__(
        self,
        persist_directory: str = "./simple_vector_db",
        collection_name: str = "documents"
    ):
        """
        Initialize the simple vector store

        Args:
            persist_directory: Directory to persist the database
            collection_name: Name of the collection
        """
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        self.db_file = os.path.join(persist_directory, f"{collection_name}.json")

        # In-memory storage
        self.documents: Dict[str, Dict[str, Any]] = {}

        # Create persist directory if it doesn't exist
        os.makedirs(persist_directory, exist_ok=True)

        # Load existing data
        self._load()

    def _load(self):
        """Load database from disk"""
        if os.path.exists(self.db_file):
            try:
                with open(self.db_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.documents = data.get('documents', {})
            except Exception as e:
                print(f"Error loading database: {e}")
                self.documents = {}

    def _save(self):
        """Save database to disk"""
        try:
            data = {
                'documents': self.documents,
                'collection_name': self.collection_name
            }
            with open(self.db_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"Error saving database: {e}")

    def _cosine_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """Calculate cosine similarity between two vectors"""
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0

        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        magnitude1 = math.sqrt(sum(a * a for a in vec1))
        magnitude2 = math.sqrt(sum(b * b for b in vec2))

        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0

        return dot_product / (magnitude1 * magnitude2)

    def add_document(
        self,
        doc_id: str,
        content: str,
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Add a document to the store

        Args:
            doc_id: Unique document ID
            content: Document text content
            embedding: Document embedding vector
            metadata: Optional metadata
        """
        self.documents[doc_id] = {
            'id': doc_id,
            'content': content,
            'embedding': embedding,
            'metadata': metadata or {}
        }
        self._save()

    def add_documents(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """
        Add multiple documents to the store

        Args:
            documents: List of document texts
            embeddings: List of embedding vectors
            metadatas: Optional list of metadata dicts
            ids: Optional list of document IDs

        Returns:
            List of document IDs
        """
        if ids is None:
            ids = [str(uuid.uuid4()) for _ in documents]

        if metadatas is None:
            metadatas = [{}] * len(documents)

        # Bulk insert all documents into memory first, then write once.
        # Calling add_document() per item would invoke _save() on every
        # insertion, serialising the entire store N times (O(n²) disk I/O).
        for doc_id, content, embedding, metadata in zip(ids, documents, embeddings, metadatas):
            self.documents[doc_id] = {
                'id': doc_id,
                'content': content,
                'embedding': embedding,
                'metadata': metadata or {}
            }
        self._save()
        return ids

    def search(
        self,
        query_embedding: List[float],
        n_results: int = 5,
        min_similarity: float = 0.0
    ) -> Dict[str, Any]:
        """
        Search for similar documents

        Args:
            query_embedding: Query embedding vector
            n_results: Number of results to return
            min_similarity: Minimum similarity threshold

        Returns:
            Dictionary with ids, documents, metadatas, and distances
        """
        # Calculate similarities
        similarities = []
        for doc_id, doc_data in self.documents.items():
            similarity = self._cosine_similarity(query_embedding, doc_data['embedding'])

            if similarity >= min_similarity:
                similarities.append({
                    'id': doc_id,
                    'similarity': similarity,
                    'distance': 1 - similarity,  # Convert to distance
                    'content': doc_data['content'],
                    'metadata': doc_data['metadata']
                })

        # Sort by similarity (descending)
        similarities.sort(key=lambda x: x['similarity'], reverse=True)

        # Take top n_results
        results = similarities[:n_results]

        # Format results
        return {
            'ids': [r['id'] for r in results],
            'documents': [r['content'] for r in results],
            'metadatas': [r['metadata'] for r in results],
            'distances': [r['distance'] for r in results]
        }

    def get_document(self, doc_id: str) -> Optional[Dict[str, Any]]:
        """Get a document by ID"""
        return self.documents.get(doc_id)

    def delete_document(self, doc_id: str):
        """Delete a document by ID"""
        if doc_id in self.documents:
            del self.documents[doc_id]
            self._save()

    def delete_documents(self, doc_ids: List[str]):
        """Delete multiple documents"""
        for doc_id in doc_ids:
            if doc_id in self.documents:
                del self.documents[doc_id]
        self._save()

    def count(self) -> int:
        """Get the number of documents in the collection"""
        return len(self.documents)

    def reset(self):
        """Clear all documents"""
        self.documents = {}
        self._save()


class SimpleRetriever:
    """
    Simplified retriever using SimpleVectorStore
    Compatible API with ChromaRetriever
    """

    def __init__(
        self,
        collection_name: str = "audit_documents",
        persist_directory: str = "./simple_vector_db",
        embedding_service: Optional[Any] = None
    ):
        """
        Initialize the simple retriever

        Args:
            collection_name: Name of the collection
            persist_directory: Directory to persist the database
            embedding_service: Embedding service instance
        """
        from .embeddings import EmbeddingService

        self.collection_name = collection_name
        self.embedding_service = embedding_service or EmbeddingService()
        self.store = SimpleVectorStore(persist_directory, collection_name)

    async def add_documents(
        self,
        documents: List[str],
        metadatas: Optional[List[Dict[str, Any]]] = None,
        ids: Optional[List[str]] = None
    ) -> List[str]:
        """Add documents to the collection"""
        # Generate embeddings
        embeddings = await self.embedding_service.embed_documents(documents)

        # Add to store
        return self.store.add_documents(documents, embeddings, metadatas, ids)

    async def add_document(
        self,
        document: str,
        metadata: Optional[Dict[str, Any]] = None,
        doc_id: Optional[str] = None
    ) -> str:
        """Add a single document"""
        doc_id = doc_id or str(uuid.uuid4())
        embedding = await self.embedding_service.embed_text(document)
        self.store.add_document(doc_id, document, embedding, metadata)
        return doc_id

    async def search(
        self,
        query: str,
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None,
        where_document: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Search for documents similar to the query"""
        # Generate query embedding
        query_embedding = await self.embedding_service.embed_query(query)

        # Search in store
        results = self.store.search(query_embedding, n_results)

        # Apply metadata filters if provided
        if where:
            filtered_results = self._apply_metadata_filter(results, where)
            return filtered_results

        return results

    def _apply_metadata_filter(
        self,
        results: Dict[str, Any],
        where: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Apply metadata filtering to results"""
        filtered_ids = []
        filtered_docs = []
        filtered_metadatas = []
        filtered_distances = []

        for i, metadata in enumerate(results['metadatas']):
            if self._matches_filter(metadata, where):
                filtered_ids.append(results['ids'][i])
                filtered_docs.append(results['documents'][i])
                filtered_metadatas.append(metadata)
                filtered_distances.append(results['distances'][i])

        return {
            'ids': filtered_ids,
            'documents': filtered_docs,
            'metadatas': filtered_metadatas,
            'distances': filtered_distances
        }

    def _matches_filter(self, metadata: Dict[str, Any], where: Dict[str, Any]) -> bool:
        """Check if metadata matches filter criteria"""
        for key, value in where.items():
            if key not in metadata or metadata[key] != value:
                return False
        return True

    async def get_relevant_documents(
        self,
        query: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7
    ) -> List[Dict[str, Any]]:
        """Get relevant documents with similarity filtering"""
        results = await self.search(query, n_results)

        relevant_docs = []
        for i, distance in enumerate(results['distances']):
            similarity = 1 - distance

            if similarity >= similarity_threshold:
                relevant_docs.append({
                    'id': results['ids'][i],
                    'content': results['documents'][i],
                    'metadata': results['metadatas'][i],
                    'similarity': similarity
                })

        return relevant_docs

    def delete_document(self, doc_id: str):
        """Delete a document"""
        self.store.delete_document(doc_id)

    def delete_documents(self, doc_ids: List[str]):
        """Delete multiple documents"""
        self.store.delete_documents(doc_ids)

    def get_collection_count(self) -> int:
        """Get the number of documents"""
        return self.store.count()

    def reset_collection(self):
        """Reset (clear) the collection"""
        self.store.reset()

    async def close(self):
        """Close connections"""
        await self.embedding_service.close()
