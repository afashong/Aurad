"""
AI Service - Integrates RAG pipeline with agent orchestration
"""
import os
from typing import List, Dict, Optional, Any
from ..ai.rag_pipeline import RAGPipeline
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class AIService:
    """Main AI service integrating RAG and agent capabilities"""

    def __init__(
        self,
        ollama_url: str = None,
        collection_name: str = "audit_documents",
        persist_directory: str = "./chroma_db"
    ):
        """
        Initialize the AI service

        Args:
            ollama_url: URL of the Ollama API (defaults to OLLAMA_API_URL env var)
            collection_name: ChromaDB collection name
            persist_directory: Directory to persist ChromaDB
        """
        self.ollama_url = ollama_url or os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        self.rag_pipeline = RAGPipeline(
            ollama_url=self.ollama_url,
            collection_name=collection_name,
            persist_directory=persist_directory
        )

    async def chat(
        self,
        messages: List[Dict[str, str]],
        use_rag: bool = True,
        n_results: int = 5,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Chat with the AI assistant

        Args:
            messages: List of message dicts with 'role' and 'content'
            use_rag: Whether to use RAG for context retrieval
            n_results: Number of documents to retrieve for context

        Returns:
            Dictionary containing response and metadata
        """
        try:
            if use_rag:
                result = await self.rag_pipeline.chat(
                    messages=messages,
                    n_results=n_results,
                    filters=filters,
                )
                return {
                    "response": result["response"],
                    "sources": result.get("sources", []),
                    "type": "rag_chat"
                }
            else:
                # Direct LLM chat without RAG
                response = await self.rag_pipeline.llm_service.chat(messages)
                return {
                    "response": response,
                    "sources": [],
                    "type": "direct_chat"
                }

        except Exception as e:
            logger.error(f"Error in chat: {e}")
            raise

    async def rag_query(
        self,
        query: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        system_prompt: Optional[str] = None,
        current_audit: Optional[Dict[str, Any]] = None,
        auto_route: bool = True,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Query the RAG system with optional automatic collection routing

        Args:
            query: User's question
            n_results: Number of relevant documents to retrieve
            similarity_threshold: Minimum similarity for retrieved docs
            system_prompt: Optional system prompt
            current_audit: Current audit context for enhanced results
            auto_route: Whether to use automatic collection routing

        Returns:
            Dictionary containing answer and source documents
        """
        try:
            if auto_route:
                # Use intelligent routing based on query classification
                result = await self.rag_pipeline.query_with_auto_routing(
                    question=query,
                    n_results=n_results,
                    similarity_threshold=similarity_threshold,
                    current_audit=current_audit,
                    system_prompt=system_prompt,
                    filters=filters,
                )
            else:
                # Use standard single-collection query
                result = await self.rag_pipeline.query(
                    question=query,
                    n_results=n_results,
                    similarity_threshold=similarity_threshold,
                    system_prompt=system_prompt,
                    filters=filters,
                )
            return result

        except Exception as e:
            logger.error(f"Error in RAG query: {e}")
            raise

    def classify_query(self, query: str) -> str:
        """
        Classify a query to understand its intent

        Args:
            query: User's question

        Returns:
            Query classification type
        """
        return self.rag_pipeline.classify_query(query)

    async def ingest_document(
        self,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        collection_name: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Ingest a document into the RAG system

        Args:
            content: Document content
            metadata: Optional metadata
            chunk_size: Size of text chunks
            chunk_overlap: Overlap between chunks

        Returns:
            Dictionary with ingestion results
        """
        try:
            chunk_ids = await self.rag_pipeline.ingest_document(
                content=content,
                metadata=metadata,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                collection_name=collection_name,
            )

            return {
                "success": True,
                "chunks_created": len(chunk_ids),
                "chunk_ids": chunk_ids
            }

        except Exception as e:
            logger.error(f"Error ingesting document: {e}")
            return {
                "success": False,
                "error": str(e)
            }

    async def search_documents(
        self,
        query: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant documents

        Args:
            query: Search query
            n_results: Number of results to return
            similarity_threshold: Minimum similarity score

        Returns:
            List of relevant documents
        """
        try:
            docs = await self.rag_pipeline.retriever.get_relevant_documents(
                query=query,
                n_results=n_results,
                similarity_threshold=similarity_threshold,
                filters=filters,
            )
            return docs

        except Exception as e:
            logger.error(f"Error searching documents: {e}")
            raise

    async def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the document collection

        Returns:
            Dictionary with collection statistics
        """
        return await self.rag_pipeline.get_collection_stats()

    async def clear_collection(self, collection_name: str = None):
        """Clear all documents from a collection"""
        await self.rag_pipeline.clear_collection(collection_name)

    async def search_across_collections(
        self,
        query: str,
        collection_names: List[str],
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        min_score: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        Search for relevant documents across multiple collections

        Args:
            query: Search query
            collection_names: List of collection names to search
            top_k: Number of results to return
            filters: Optional metadata filters
            min_score: Minimum similarity score

        Returns:
            List of relevant documents from all collections
        """
        try:
            docs = await self.rag_pipeline.retriever.retrieve_from_multiple_collections(
                query=query,
                collection_names=collection_names,
                top_k=top_k,
                filters=filters,
                min_score=min_score
            )
            return docs

        except Exception as e:
            logger.error(f"Error searching across collections: {e}")
            raise

    def list_collections(self) -> List[str]:
        """
        List all available collections

        Returns:
            List of collection names
        """
        return self.rag_pipeline.retriever.list_collections()

    def get_collection_info(self, collection_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Get information about a collection

        Args:
            collection_name: Name of collection (uses default if not provided)

        Returns:
            Dictionary with collection information
        """
        return self.rag_pipeline.retriever.get_collection_info(collection_name)

    async def close(self):
        """Close all services and connections"""
        await self.rag_pipeline.close()
