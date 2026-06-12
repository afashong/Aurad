"""
RAG (Retrieval-Augmented Generation) Pipeline Orchestrator
Coordinates document retrieval and LLM generation
"""
import os
from typing import List, Dict, Optional, Any
from .retriever import ChromaRetriever
from .llm_service import LLMService
from .embeddings import EmbeddingService
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RAGPipeline:
    """Orchestrates the RAG flow: Query -> Retrieve -> Augment -> Generate"""

    # Collection mappings for different query types
    COLLECTION_MAP = {
        "policy": ["audit_policies", "regulations", "control_frameworks"],
        "audit": ["past_audits", "audit_procedures"],
        "evidence": ["evidence_library"],
        "compliance": ["audit_policies", "control_frameworks", "regulations"],
        "risk": ["risk_assessments", "past_audits"],
        "general": ["audit_documents"]
    }

    def __init__(
        self,
        ollama_url: str = None,
        collection_name: str = "audit_documents",
        persist_directory: str = "./chroma_db",
        embedding_backend: str = "local",
        embedding_model: str = "all-MiniLM-L6-v2",
        llm_model: str = None,
    ):
        """
        Initialize the RAG pipeline

        Args:
            ollama_url: URL of the Ollama API
            collection_name: ChromaDB collection name
            persist_directory: Directory to persist ChromaDB
            embedding_backend: Backend for embeddings ('local' or 'ollama')
            embedding_model: Model to use for embeddings
                - For local: 'all-MiniLM-L6-v2', 'all-mpnet-base-v2', etc.
                - For ollama: 'nomic-embed-text', etc.
            llm_model: Model to use for generation
        """
        self.ollama_url = ollama_url or os.getenv('OLLAMA_API_URL', 'http://localhost:11434')
        self.llm_model = llm_model or os.getenv('AGENT_MODEL_ANALYST', 'qwen2.5:14b-instruct')
        self.default_collection = collection_name

        # Initialize embedding service with selected backend
        if embedding_backend == "local":
            self.embedding_service = EmbeddingService(
                backend="local",
                local_model=embedding_model
            )
        else:
            self.embedding_service = EmbeddingService(
                backend="ollama",
                ollama_url=self.ollama_url,
                ollama_model=embedding_model
            )

        self.retriever = ChromaRetriever(
            collection_name=collection_name,
            persist_directory=persist_directory,
            embedding_service=self.embedding_service
        )
        self.llm_service = LLMService(
            ollama_url=self.ollama_url,
            model=self.llm_model
        )

    def classify_query(self, query: str) -> str:
        """
        Classify query to determine which collections to search

        Args:
            query: User's question

        Returns:
            Query type classification
        """
        query_lower = query.lower()

        # Policy-related queries
        if any(word in query_lower for word in ["policy", "standard", "iso", "pci", "swift", "regulation"]):
            return "policy"

        # Audit-related queries
        elif any(word in query_lower for word in ["finding", "audit", "report", "assessment"]):
            return "audit"

        # Evidence-related queries
        elif any(word in query_lower for word in ["evidence", "document", "proof", "documentation"]):
            return "evidence"

        # Compliance-related queries
        elif any(word in query_lower for word in ["compliance", "control", "requirement"]):
            return "compliance"

        # Risk-related queries
        elif any(word in query_lower for word in ["risk", "vulnerability", "threat", "impact"]):
            return "risk"

        # Default to general
        else:
            return "general"

    def get_collections_for_query(self, query: str) -> List[str]:
        """
        Get appropriate collections based on query classification

        Args:
            query: User's question

        Returns:
            List of collection names to search
        """
        query_type = self.classify_query(query)
        collections = self.COLLECTION_MAP.get(query_type, [self.default_collection])

        # If mapped collections don't exist, fall back to default
        available_collections = self.retriever.list_collections()
        valid_collections = [c for c in collections if c in available_collections]

        if not valid_collections:
            logger.warning(f"No mapped collections found for {query_type}, using default")
            return [self.default_collection]

        return valid_collections

    def build_enhanced_context(
        self,
        query: str,
        retrieved_docs: List[Dict[str, Any]],
        current_audit: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Build enhanced context string with audit-specific information

        Args:
            query: User's question
            retrieved_docs: Retrieved documents
            current_audit: Current audit context (optional)

        Returns:
            Formatted context string
        """
        context_parts = []

        # Add current audit context if available
        if current_audit:
            context_parts.append(f"""
CURRENT AUDIT CONTEXT:
- Audit: {current_audit.get('name', 'N/A')} ({current_audit.get('code', 'N/A')})
- Phase: {current_audit.get('phase', 'N/A')}
- Risk Level: {current_audit.get('risk', 'N/A')}
- Department: {current_audit.get('department', 'N/A')}
""")

        # Add retrieved documents
        if retrieved_docs:
            context_parts.append("\nRELEVANT DOCUMENTS:")
            for i, doc in enumerate(retrieved_docs, 1):
                metadata = doc.get("metadata", {})
                source = metadata.get("source", metadata.get("filename", "Unknown"))
                doc_type = metadata.get("type", metadata.get("document_type", "Document"))
                score = doc.get("similarity", doc.get("score", 0))
                collection = doc.get("collection", "unknown")

                # Truncate content for context
                content = doc.get("content", "")
                max_length = 1500
                if len(content) > max_length:
                    content = content[:max_length] + "..."

                context_parts.append(f"""
[{i}] {doc_type} - {source} (Relevance: {score:.2f}, Collection: {collection})
{content}
""")

        return "\n".join(context_parts)

    async def query_with_auto_routing(
        self,
        question: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        current_audit: Optional[Dict[str, Any]] = None,
        chat_history: Optional[List[Dict[str, str]]] = None,
        system_prompt: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Query with automatic collection routing based on query classification

        Args:
            question: User's question
            n_results: Number of relevant documents to retrieve
            similarity_threshold: Minimum similarity for retrieved docs
            current_audit: Current audit context
            chat_history: Previous conversation messages
            system_prompt: Optional system prompt for the LLM

        Returns:
            Dictionary containing answer, sources, and metadata
        """
        logger.info(f"Processing query with auto-routing: {question}")

        # Step 1: Classify and route to appropriate collections
        collections = self.get_collections_for_query(question)
        logger.info(f"Routing to collections: {collections}")

        # Step 2: Retrieve relevant documents from multiple collections
        relevant_docs = await self.retriever.retrieve_from_multiple_collections(
            query=question,
            collection_names=collections,
            top_k=n_results,
            filters=filters,
            min_score=similarity_threshold
        )

        if not relevant_docs:
            logger.warning("No relevant documents found")
            return {
                "answer": "I don't have enough information to answer that question based on the available documents.",
                "sources": [],
                "context_used": [],
                "collections_searched": collections
            }

        # Step 3: Build enhanced context
        context = self.build_enhanced_context(question, relevant_docs, current_audit)

        # Step 4: Determine task type for model selection
        task_type = self._determine_task_type(question, len(relevant_docs))

        # Step 5: Build augmented prompt
        augmented_prompt = self._build_augmented_prompt(question, context, system_prompt)

        # Step 6: Generate answer using LLM with appropriate model
        answer = await self.llm_service.generate(
            augmented_prompt,
            task_type=task_type
        )

        logger.info("Successfully generated answer with auto-routing")

        return {
            "answer": answer,
            "sources": [
                {
                    "id": doc["id"],
                    "similarity": doc["similarity"],
                    "metadata": doc["metadata"],
                    "collection": doc.get("collection", "unknown")
                }
                for doc in relevant_docs
            ],
            "context_used": [doc["content"] for doc in relevant_docs],
            "collections_searched": collections,
            "query_type": self.classify_query(question)
        }

    def _determine_task_type(self, query: str, num_docs: int) -> str:
        """
        Determine appropriate task type based on query complexity

        Args:
            query: User's question
            num_docs: Number of retrieved documents

        Returns:
            Task type for model selection: quick_response (fast/7b), chat (fast/7b), document_analysis (balanced/14b), report_generation/powerful), risk_assessment (powerful), compliance_check (powerful)
        """
        query_lower = query.lower()

        # === POWERFUL (32b) - Complex, high-stakes ===
        # Report generation keywords
        if any(word in query_lower for word in ["report", "summary", "generate", "create", "draft"]):
            return "report_generation"
        
        # Risk assessment keywords
        if any(word in query_lower for word in ["risk", "threat", "vulnerability", "impact", "likelihood"]):
            return "risk_assessment"
        
        # Compliance check keywords
        if any(word in query_lower for word in ["compliance", "compliant", "iso", "pci", "swift", "regulation", "audit finding"]):
            return "compliance_check"
        
        # === BALANCED (14b) - Moderate complexity ===
        # Analysis and comparison
        if any(word in query_lower for word in ["analyze", "compare", "assess", "evaluate", "review", "explain", "detail"]):
            return "document_analysis"
        
        # Many documents retrieved = complex query
        if num_docs > 3:
            return "document_analysis"
        
        # === FAST (7b) - Simple queries (default) ===
        # Default to quick chat
        return "quick_response"

    async def ingest_document(
        self,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        collection_name: Optional[str] = None,
    ) -> List[str]:
        """
        Ingest a document into the RAG system

        Args:
            content: Document content
            metadata: Optional metadata
            chunk_size: Size of text chunks
            chunk_overlap: Overlap between chunks

        Returns:
            List of chunk IDs
        """
        logger.info(f"Ingesting document with length {len(content)}")

        # Split document into chunks
        chunks = self._chunk_text(content, chunk_size, chunk_overlap)

        # Add metadata to each chunk
        chunk_metadatas = []
        for i, chunk in enumerate(chunks):
            chunk_metadata = metadata.copy() if metadata else {}
            chunk_metadata["chunk_index"] = i
            chunk_metadata["total_chunks"] = len(chunks)
            chunk_metadatas.append(chunk_metadata)

        # Store chunks in vector database
        chunk_ids = await self.retriever.add_documents(
            documents=chunks,
            metadatas=chunk_metadatas,
            collection_name=collection_name,
        )

        logger.info(f"Successfully ingested {len(chunks)} chunks")
        return chunk_ids

    async def query(
        self,
        question: str,
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        system_prompt: Optional[str] = None,
        task_type: str = "document_analysis",
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process a query through the RAG pipeline

        Args:
            question: User's question
            n_results: Number of relevant documents to retrieve
            similarity_threshold: Minimum similarity for retrieved docs
            system_prompt: Optional system prompt for the LLM
            task_type: Type of task for model selection (default: document_analysis)

        Returns:
            Dictionary containing answer and source documents
        """
        logger.info(f"Processing query: {question}")

        # Step 1: Retrieve relevant documents
        relevant_docs = await self.retriever.get_relevant_documents(
            query=question,
            n_results=n_results,
            similarity_threshold=similarity_threshold,
            filters=filters,
        )

        if not relevant_docs:
            logger.warning("No relevant documents found")
            return {
                "answer": "I don't have enough information to answer that question based on the available documents.",
                "sources": [],
                "context_used": []
            }

        # Step 2: Build context from retrieved documents
        context = self._build_context(relevant_docs)

        # Step 3: Build prompt with context
        augmented_prompt = self._build_augmented_prompt(question, context, system_prompt)

        # Step 4: Generate answer using LLM with task-based model selection
        answer = await self.llm_service.generate(
            augmented_prompt,
            task_type=task_type
        )

        logger.info("Successfully generated answer")

        return {
            "answer": answer,
            "sources": [
                {
                    "id": doc["id"],
                    "similarity": doc["similarity"],
                    "metadata": doc["metadata"]
                }
                for doc in relevant_docs
            ],
            "context_used": [doc["content"] for doc in relevant_docs]
        }

    async def chat(
        self,
        messages: List[Dict[str, str]],
        n_results: int = 5,
        similarity_threshold: float = 0.7,
        task_type: str = "chat",
        filters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Process a chat conversation with RAG context

        Args:
            messages: List of message dicts with 'role' and 'content'
            n_results: Number of relevant documents to retrieve
            similarity_threshold: Minimum similarity for retrieved docs
            task_type: Type of task for model selection (default: chat)

        Returns:
            Dictionary containing response and sources
        """
        # Get the last user message as the query
        user_message = next(
            (m["content"] for m in reversed(messages) if m["role"] == "user"),
            None
        )

        if not user_message:
            return {
                "response": "No user message found",
                "sources": []
            }

        # Retrieve relevant context
        relevant_docs = await self.retriever.get_relevant_documents(
            query=user_message,
            n_results=n_results,
            similarity_threshold=similarity_threshold,
            filters=filters,
        )

        # Build context
        context = self._build_context(relevant_docs)

        # Add context to the conversation
        system_message = {
            "role": "system",
            "content": f"You are a helpful assistant. Use the following context to answer questions:\n\n{context}"
        }

        # Build full conversation with context
        full_messages = [system_message] + messages

        # Generate response with task-based model selection
        response = await self.llm_service.chat(
            full_messages,
            task_type=task_type
        )

        return {
            "response": response,
            "sources": [
                {
                    "id": doc["id"],
                    "similarity": doc["similarity"],
                    "metadata": doc["metadata"]
                }
                for doc in relevant_docs
            ]
        }

    def _chunk_text(
        self,
        text: str,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> List[str]:
        """
        Split text into overlapping chunks

        Args:
            text: Text to chunk
            chunk_size: Maximum size of each chunk
            chunk_overlap: Overlap between consecutive chunks

        Returns:
            List of text chunks
        """
        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size
            chunk = text[start:end]

            # Try to break at sentence boundary
            if end < len(text):
                last_period = chunk.rfind('.')
                last_newline = chunk.rfind('\n')
                break_point = max(last_period, last_newline)

                if break_point > chunk_size * 0.5:  # Only break if we're past halfway
                    chunk = text[start:start + break_point + 1]
                    end = start + break_point + 1

            chunks.append(chunk.strip())
            start = end - chunk_overlap

        return [c for c in chunks if c]  # Filter empty chunks

    def _build_context(self, relevant_docs: List[Dict[str, Any]]) -> str:
        """
        Build context string from relevant documents

        Args:
            relevant_docs: List of relevant document dictionaries

        Returns:
            Formatted context string
        """
        context_parts = []
        for i, doc in enumerate(relevant_docs, 1):
            metadata_str = ""
            if doc.get("metadata"):
                metadata_items = [
                    f"{k}: {v}"
                    for k, v in doc["metadata"].items()
                    if k not in ["chunk_index", "total_chunks"]
                ]
                if metadata_items:
                    metadata_str = f" ({', '.join(metadata_items)})"

            context_parts.append(
                f"[Document {i}{metadata_str}]\n{doc['content']}\n"
            )

        return "\n".join(context_parts)

    def _build_augmented_prompt(
        self,
        question: str,
        context: str,
        system_prompt: Optional[str] = None
    ) -> str:
        """
        Build the augmented prompt with context

        Args:
            question: User's question
            context: Retrieved context
            system_prompt: Optional system prompt

        Returns:
            Complete prompt with context
        """
        default_system_prompt = """You are an expert assistant helping with audit and compliance tasks.
Use the provided context to answer questions accurately. If the context doesn't contain
enough information to answer the question, say so clearly."""

        system = system_prompt or default_system_prompt

        prompt = f"""{system}

Context:
{context}

Question: {question}

Answer:"""

        return prompt

    async def get_collection_stats(self) -> Dict[str, Any]:
        """
        Get statistics about the document collection

        Returns:
            Dictionary with collection statistics
        """
        count = self.retriever.get_collection_count()
        return {
            "total_documents": count,
            "collection_name": self.retriever.collection_name
        }

    async def clear_collection(self, collection_name: str = None):
        """Clear all documents from a collection"""
        name = collection_name or self.retriever.collection_name
        self.retriever.reset_collection(collection_name)
        logger.info(f"Collection cleared: {name}")

    async def close(self):
        """Close all services"""
        await self.retriever.close()
        await self.llm_service.close()
