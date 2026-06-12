"""
Main ingestion pipeline orchestrator for AURA RAG system
Handles document processing, chunking, and embedding storage
"""

from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

from .processors.base import BaseDocumentProcessor, ProcessedDocument
from .processors.pdf_processor import PDFProcessor
from .processors.docx_processor import DOCXProcessor
from .processors.xlsx_processor import XLSXProcessor
from .processors.text_processor import TextProcessor
from .processors.audit_report_processor import AuditReportProcessor

from .chunkers.semantic_chunker import SemanticChunker
from .chunkers.fixed_chunker import FixedChunker
from .chunkers.audit_chunker import AuditChunker

from .metadata.extractors import MetadataExtractor

from ..embeddings import EmbeddingService
from ..retriever import ChromaRetriever
from ..access_scope import normalise_chunk_metadata

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """
    Main ingestion pipeline for processing and storing documents

    Features:
    - Automatic processor selection based on file type
    - Multiple chunking strategies (semantic, fixed, audit-aware)
    - Metadata extraction and enrichment
    - Embedding generation and vector storage
    - Collection-based organization
    """

    def __init__(
        self,
        embedding_service: EmbeddingService,
        retriever: ChromaRetriever,
        default_chunker: str = "semantic"
    ):
        self.embedding_service = embedding_service
        self.retriever = retriever
        self.metadata_extractor = MetadataExtractor()

        # Initialize processors
        self.processors: Dict[str, BaseDocumentProcessor] = {
            'pdf': PDFProcessor(),
            'docx': DOCXProcessor(),
            'doc': DOCXProcessor(),
            'xlsx': XLSXProcessor(),
            'xls': XLSXProcessor(),
            'txt': TextProcessor(),
            'md': TextProcessor(),
            'audit_report': AuditReportProcessor()  # ECAP format
        }

        # Initialize chunkers
        self.chunkers = {
            'semantic': SemanticChunker(),
            'fixed': FixedChunker(),
            'audit': AuditChunker()
        }

        self.default_chunker = default_chunker

    async def ingest_file(
        self,
        file_path: Path,
        collection_name: str = "audit_documents",
        metadata: Optional[Dict[str, Any]] = None,
        chunker_type: Optional[str] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> Dict[str, Any]:
        """
        Ingest a file into the RAG system

        Args:
            file_path: Path to the file to ingest
            collection_name: Target collection for storage
            metadata: Additional metadata to attach
            chunker_type: Type of chunker to use (semantic/fixed/audit)
            chunk_size: Size of chunks for fixed chunker
            chunk_overlap: Overlap between chunks

        Returns:
            Dict with ingestion results (document_id, chunks_created, etc.)
        """
        try:
            logger.info(f"Starting ingestion for: {file_path}")

            # 1. Detect file type and select processor
            file_extension = file_path.suffix.lower().lstrip('.')
            processor = self._select_processor(file_extension, metadata)

            if not processor:
                raise ValueError(f"No processor found for file type: {file_extension}")

            # 2. Process document
            logger.info(f"Processing with {processor.__class__.__name__}")
            processed_doc: ProcessedDocument = processor.process(file_path)

            if not processed_doc.success:
                return {
                    'success': False,
                    'error': processed_doc.error,
                    'document_id': file_path.stem
                }

            # 3. Extract and enrich metadata
            extracted_metadata = self.metadata_extractor.extract(
                file_path,
                processed_doc.content
            )

            # Merge processed metadata with extracted and provided metadata
            final_metadata = {
                **processed_doc.metadata,
                **extracted_metadata,
                **(metadata or {})
            }
            final_metadata['source_file'] = str(file_path)
            final_metadata['file_type'] = file_extension
            final_metadata = normalise_chunk_metadata(final_metadata, collection_name)

            # Store tables if any
            if processed_doc.tables:
                final_metadata['has_tables'] = True
                final_metadata['table_count'] = len(processed_doc.tables)

            # 4. Chunk the content
            chunker = self._select_chunker(chunker_type, final_metadata)
            logger.info(f"Chunking with {chunker.__class__.__name__}")

            chunks = await chunker.chunk(
                processed_doc.content,
                metadata=final_metadata,
                chunk_size=chunk_size,
                overlap=chunk_overlap
            )

            logger.info(f"Created {len(chunks)} chunks")

            # 5. Generate embeddings
            logger.info("Generating embeddings...")
            texts = [chunk['text'] for chunk in chunks]
            embeddings = await self.embedding_service.embed_batch(texts)

            # 6. Store in vector database
            logger.info(f"Storing in collection: {collection_name}")

            # Ensure collection exists
            await self.retriever.get_or_create_collection(collection_name)

            # Prepare documents for storage
            ids = [f"{file_path.stem}_{i}" for i in range(len(chunks))]
            metadatas = []

            for i, chunk in enumerate(chunks):
                chunk_metadata = {
                    **final_metadata,
                    'chunk_index': i,
                    'total_chunks': len(chunks),
                    'chunk_type': chunk.get('type', 'content')
                }
                # Add any chunk-specific metadata
                if 'metadata' in chunk:
                    chunk_metadata.update(chunk['metadata'])

                metadatas.append(normalise_chunk_metadata(chunk_metadata, collection_name))

            # Add to collection
            collection = self.retriever.client.get_collection(collection_name)
            collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas
            )

            logger.info(f"Successfully ingested {file_path.name}")

            return {
                'success': True,
                'document_id': file_path.stem,
                'chunks_created': len(chunks),
                'collection': collection_name,
                'metadata': final_metadata
            }

        except Exception as e:
            logger.error(f"Error ingesting {file_path}: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'document_id': file_path.stem if file_path else None
            }

    async def ingest_text(
        self,
        content: str,
        document_id: str,
        collection_name: str = "audit_documents",
        metadata: Optional[Dict[str, Any]] = None,
        chunker_type: Optional[str] = None,
        chunk_size: int = 1000,
        chunk_overlap: int = 200
    ) -> Dict[str, Any]:
        """
        Ingest raw text content directly

        Args:
            content: Text content to ingest
            document_id: Unique identifier for the document
            collection_name: Target collection
            metadata: Document metadata
            chunker_type: Type of chunker to use
            chunk_size: Size of chunks
            chunk_overlap: Overlap between chunks

        Returns:
            Dict with ingestion results
        """
        try:
            logger.info(f"Starting text ingestion for: {document_id}")

            # 1. Prepare metadata
            final_metadata = metadata or {}
            final_metadata['document_id'] = document_id
            final_metadata['source_type'] = 'text'
            final_metadata = normalise_chunk_metadata(final_metadata, collection_name)

            # 2. Chunk the content
            chunker = self._select_chunker(chunker_type, final_metadata)
            chunks = await chunker.chunk(
                content,
                metadata=final_metadata,
                chunk_size=chunk_size,
                overlap=chunk_overlap
            )

            logger.info(f"Created {len(chunks)} chunks")

            # 3. Generate embeddings
            texts = [chunk['text'] for chunk in chunks]
            embeddings = await self.embedding_service.embed_batch(texts)

            # 4. Store in vector database
            await self.retriever.get_or_create_collection(collection_name)

            ids = [f"{document_id}_{i}" for i in range(len(chunks))]
            metadatas = []

            for i, chunk in enumerate(chunks):
                chunk_metadata = {
                    **final_metadata,
                    'chunk_index': i,
                    'total_chunks': len(chunks),
                    'chunk_type': chunk.get('type', 'content')
                }
                if 'metadata' in chunk:
                    chunk_metadata.update(chunk['metadata'])

                metadatas.append(normalise_chunk_metadata(chunk_metadata, collection_name))

            collection = self.retriever.client.get_collection(collection_name)
            collection.add(
                ids=ids,
                embeddings=embeddings,
                documents=texts,
                metadatas=metadatas
            )

            logger.info(f"Successfully ingested text: {document_id}")

            return {
                'success': True,
                'document_id': document_id,
                'chunks_created': len(chunks),
                'collection': collection_name,
                'metadata': final_metadata
            }

        except Exception as e:
            logger.error(f"Error ingesting text {document_id}: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'document_id': document_id
            }

    async def ingest_batch(
        self,
        files: List[Path],
        collection_name: str = "audit_documents",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Ingest multiple files in batch

        Args:
            files: List of file paths to ingest
            collection_name: Target collection
            metadata: Common metadata for all files

        Returns:
            Dict with batch ingestion results
        """
        results = []
        successful = 0
        failed = 0

        for file_path in files:
            result = await self.ingest_file(file_path, collection_name, metadata)
            results.append(result)

            if result['success']:
                successful += 1
            else:
                failed += 1

        return {
            'total': len(files),
            'successful': successful,
            'failed': failed,
            'results': results
        }

    def _select_processor(
        self,
        file_extension: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[BaseDocumentProcessor]:
        """Select appropriate processor based on file type and metadata"""

        # Check if it's an audit report (ECAP format)
        if metadata and metadata.get('document_type') == 'audit_report':
            return self.processors.get('audit_report')

        # Otherwise use extension-based selection
        return self.processors.get(file_extension)

    def _select_chunker(
        self,
        chunker_type: Optional[str],
        metadata: Dict[str, Any]
    ):
        """Select appropriate chunker based on type and metadata"""

        # Use specified chunker type if provided
        if chunker_type and chunker_type in self.chunkers:
            return self.chunkers[chunker_type]

        # Auto-select based on document type
        doc_type = metadata.get('document_type', '').lower()

        if 'audit' in doc_type or 'report' in doc_type:
            return self.chunkers['audit']
        elif doc_type in ['policy', 'procedure', 'regulation']:
            return self.chunkers['semantic']
        else:
            return self.chunkers[self.default_chunker]

    def register_processor(self, file_type: str, processor: BaseDocumentProcessor):
        """Register a custom processor for a file type"""
        self.processors[file_type] = processor

    def register_chunker(self, chunker_name: str, chunker):
        """Register a custom chunker"""
        self.chunkers[chunker_name] = chunker
