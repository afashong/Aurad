# AURA Document Ingestion System

Complete document ingestion pipeline for the AURA RAG system with support for multiple file formats, intelligent chunking, and metadata extraction.

## Architecture Overview

```
┌─────────────────┐
│  Document Files │
└────────┬────────┘
         │
         ▼
┌─────────────────────────────────┐
│   IngestionPipeline             │
│                                 │
│  1. Process    (processors/)    │
│  2. Extract    (metadata/)      │
│  3. Chunk      (chunkers/)      │
│  4. Embed      (embeddings)     │
│  5. Store      (retriever)      │
└─────────────────────────────────┘
         │
         ▼
┌─────────────────┐
│   ChromaDB      │
│  (Collections)  │
└─────────────────┘
```

## Components

### 1. Document Processors (`processors/`)

Extract text and structure from various file formats.

#### Base Processor
- `BaseDocumentProcessor` - Abstract base class
- `ProcessedDocument` - Return dataclass with content, metadata, sections, tables
- Validation and error handling

#### Supported Formats

**PDF** (`pdf_processor.py`)
- Primary: pdfplumber (better text + table extraction)
- Fallback: PyPDF2
- Page markers and table formatting
- PDF metadata extraction (author, title, etc.)

**Word Documents** (`docx_processor.py`)
- `.docx` and `.doc` support
- Paragraphs, tables, headers/footers
- Document properties extraction
- Style information

**Excel Spreadsheets** (`xlsx_processor.py`)
- `.xlsx` and `.xls` support
- Multi-sheet processing
- Cell formatting and data types
- Workbook properties

**Text Files** (`text_processor.py`)
- `.txt`, `.md`, `.csv`, `.log`
- Multiple encoding support (UTF-8, Latin-1, etc.)
- Automatic encoding detection

**Audit Reports** (`audit_report_processor.py`)
- ECAP format specialization
- Section detection (Executive Summary, Findings, etc.)
- Finding severity extraction
- Recommendation and management response parsing
- Structured section output

### 2. Chunking Strategies (`chunkers/`)

Intelligent text splitting for optimal RAG performance.

**Semantic Chunker** (`semantic_chunker.py`)
- Respects paragraph and section boundaries
- Header detection and preservation
- Sentence-aware splitting
- Best for structured documents

**Fixed Chunker** (`fixed_chunker.py`)
- Fixed-size chunks with overlap
- Sentence boundary adjustment
- Configurable size and overlap
- Best for uniform processing

**Audit Chunker** (`audit_chunker.py`)
- Preserves complete findings
- Keeps recommendations with findings
- Section context maintenance
- ECAP format awareness
- Best for audit reports

### 3. Metadata Extraction (`metadata/`)

**MetadataExtractor** (`extractors.py`)

Extracts and enriches document metadata:

**File System Metadata:**
- Filename, size, timestamps
- File extension

**Content-Based Metadata:**
- Document type detection
- Compliance frameworks (ISO 27001, PCI DSS, SOX, GDPR, HIPAA, NIST, COBIT)
- Standard references (ISO, PCI, SOX)
- Risk level mentions
- Date extraction
- Entity extraction

**Audit-Specific Metadata:**
- Audit codes (AUD-2024-001 format)
- Year extraction
- Audit type detection
- Document categorization

### 4. Ingestion Pipeline (`pipeline.py`)

**IngestionPipeline** - Main orchestrator

#### Key Features:
- Automatic processor selection
- Flexible chunking strategy selection
- Metadata merging and enrichment
- Batch embedding generation
- Collection-based storage
- Comprehensive error handling

#### Usage:

```python
from ai.ingestion.pipeline import IngestionPipeline
from ai.embeddings import EmbeddingService
from ai.retriever import ChromaRetriever

# Initialize
embedding_service = EmbeddingService(backend="local")
retriever = ChromaRetriever(persist_directory="./chroma_db")
pipeline = IngestionPipeline(embedding_service, retriever)

# Ingest single file
result = await pipeline.ingest_file(
    file_path=Path("audit_report.pdf"),
    collection_name="past_audits",
    metadata={"audit_id": "AUD-2024-001"},
    chunker_type="audit"
)

# Ingest directory
result = await pipeline.ingest_batch(
    files=[Path("doc1.pdf"), Path("doc2.docx")],
    collection_name="audit_policies"
)

# Ingest text directly
result = await pipeline.ingest_text(
    content="Policy text here...",
    document_id="policy-001",
    collection_name="audit_policies"
)
```

## Collection Mapping

Documents are organized into collections based on type:

| Document Type      | Collection Name       |
|-------------------|-----------------------|
| policy            | audit_policies        |
| audit_report      | past_audits           |
| evidence          | evidence_library      |
| procedure         | audit_procedures      |
| regulation        | regulations           |
| control_framework | control_frameworks    |
| risk_assessment   | control_frameworks    |

## Installation

### Required Dependencies

```bash
# Core dependencies (already in requirements.txt)
pip install pdfplumber PyPDF2 python-docx openpyxl

# RAG dependencies (already included)
pip install chromadb sentence-transformers numpy
```

### Optional OCR Support

For scanned PDFs:
```bash
pip install pytesseract
# Also install Tesseract OCR binary for your OS
```

## Processing Flow

1. **File Validation**
   - Check file exists
   - Verify file type supported
   - Validate file size

2. **Document Processing**
   - Select appropriate processor
   - Extract text content
   - Extract tables (if applicable)
   - Generate base metadata

3. **Metadata Enrichment**
   - Extract content-based metadata
   - Detect compliance frameworks
   - Extract audit-specific info
   - Merge with provided metadata

4. **Intelligent Chunking**
   - Select chunking strategy
   - Create semantic or fixed chunks
   - Preserve document structure
   - Add chunk metadata

5. **Embedding Generation**
   - Batch process chunks
   - Use local or Ollama embeddings
   - Optimized for speed

6. **Vector Storage**
   - Create/get collection
   - Store embeddings with metadata
   - Enable semantic search

## Error Handling

The pipeline returns detailed error information:

```python
result = await pipeline.ingest_file(file_path)

if not result['success']:
    print(f"Error: {result['error']}")
    print(f"Document: {result.get('document_id')}")
else:
    print(f"Success! Created {result['chunks_created']} chunks")
    print(f"Stored in collection: {result['collection']}")
```

## Performance Considerations

### Chunk Size Guidelines

- **Small chunks (500-800 chars)**: Better precision, more chunks, slower search
- **Medium chunks (1000-1500 chars)**: Balanced approach (recommended)
- **Large chunks (2000+ chars)**: Better context, fewer chunks, may lose precision

### Batch Processing

Process multiple files efficiently:

```python
files = list(Path("./documents").glob("*.pdf"))
result = await pipeline.ingest_batch(
    files=files,
    collection_name="audit_documents"
)

print(f"Processed: {result['successful']}/{result['total']}")
print(f"Failed: {result['failed']}")
```

## Extension Points

### Custom Processor

```python
from ai.ingestion.processors.base import BaseDocumentProcessor, ProcessedDocument

class CustomProcessor(BaseDocumentProcessor):
    SUPPORTED_EXTENSIONS = ['.custom']

    def process(self, file_path: Path) -> ProcessedDocument:
        # Your processing logic
        return ProcessedDocument(
            content=extracted_text,
            metadata={'custom': 'metadata'},
            success=True
        )

# Register custom processor
pipeline.register_processor('custom', CustomProcessor())
```

### Custom Chunker

```python
class CustomChunker:
    async def chunk(self, text, metadata=None, chunk_size=None, overlap=None):
        # Your chunking logic
        return [
            {'text': chunk_text, 'type': 'content', 'metadata': {...}}
        ]

# Register custom chunker
pipeline.register_chunker('custom', CustomChunker())
```

## Testing

Run ingestion pipeline tests:

```bash
pytest backend/tests/ai/ingestion/
```

## Monitoring

Track ingestion statistics:

```python
# After ingesting files
stats = pipeline.get_ingestion_stats()
print(f"Total documents: {stats['total_documents']}")
print(f"By type: {stats['by_type']}")
print(f"By collection: {stats['by_collection']}")
print(f"Total chunks: {stats['total_chunks']}")
```

## Best Practices

1. **Document Type Detection**: Use appropriate metadata to help route documents
2. **Chunking Strategy**: Match chunker to document structure
3. **Batch Operations**: Process multiple files together for efficiency
4. **Error Logging**: Monitor failed ingestions and retry if needed
5. **Metadata**: Provide rich metadata for better retrieval
6. **Collection Organization**: Use collections to separate document types

## Troubleshooting

### PDF Processing Issues
- Install pdfplumber: `pip install pdfplumber`
- For scanned PDFs, consider OCR preprocessing

### Memory Issues
- Reduce batch size for large files
- Use fixed chunker with smaller chunks
- Process files sequentially instead of batch

### Encoding Issues
- Text processor tries multiple encodings automatically
- Convert files to UTF-8 before processing if needed

## Future Enhancements

- [ ] OCR support for scanned documents
- [ ] Image extraction from PDFs
- [ ] Email format support (.eml, .msg)
- [ ] ZIP archive processing
- [ ] Duplicate detection
- [ ] Incremental updates
- [ ] Async batch processing with progress tracking
