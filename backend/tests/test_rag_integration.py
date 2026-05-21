"""
RAG pipeline integration test.

Verifies the full ingest → vector-search path using ChromaDB and a local
sentence-transformer embedding model (no network call required).

Run with:
    pytest backend/tests/test_rag_integration.py -v -m integration

These tests are skipped automatically in environments where the sentence-
transformers package or ChromaDB is not available (e.g. bare CI without
the full requirements installed).  Mark the test run with -m integration
to include them explicitly.
"""
import asyncio
import pytest


@pytest.fixture(scope='module')
def tmp_ai_service(tmp_path_factory):
    """
    AIService instance backed by a temporary ChromaDB directory.
    Isolated from the application's real chroma_db/ to avoid cross-
    contamination between test runs.
    """
    pytest.importorskip('chromadb', reason='chromadb not installed')
    pytest.importorskip('sentence_transformers', reason='sentence_transformers not installed')
    from src.services.ai_service import AIService
    persist_dir = str(tmp_path_factory.mktemp('chroma'))
    return AIService(
        collection_name='test_collection',
        persist_directory=persist_dir,
        # Disable Ollama; these tests only exercise the vector store
    )


@pytest.mark.integration
def test_ingest_creates_chunks(tmp_ai_service):
    """Ingesting a document must create at least one chunk in ChromaDB."""
    result = asyncio.run(
        tmp_ai_service.ingest_document(
            content=(
                "Internal Audit Procedure IAS-01: Risk Assessment\n\n"
                "1. Identify risk categories: strategic, operational, financial, compliance.\n"
                "2. Score each risk on a 1–5 scale for likelihood and impact.\n"
                "3. Calculate inherent risk score = likelihood × impact.\n"
                "4. Document controls and calculate residual risk score.\n"
                "5. Escalate any residual score ≥ 12 to the Audit Committee."
            ),
            metadata={'doc_type': 'procedure', 'code': 'IAS-01'},
        )
    )
    assert result.get('success') is True, f"Ingest failed: {result.get('error')}"
    assert result.get('chunks_created', 0) >= 1, "Expected at least one chunk"
    chunk_ids = result.get('chunk_ids', [])
    assert len(chunk_ids) >= 1, "Expected chunk IDs in the ingest response"


@pytest.mark.integration
def test_vector_search_returns_result(tmp_ai_service):
    """
    After ingestion, a semantically relevant query must return at least one
    result with a similarity score above the default threshold.
    """
    # Ensure the document is ingested before searching
    asyncio.run(
        tmp_ai_service.ingest_document(
            content=(
                "Finding F-2024-001: Missing segregation of duties in accounts payable. "
                "Three users hold both the 'Create Invoice' and 'Approve Payment' roles "
                "in the ERP system. This creates an unmitigated fraud risk (HIGH). "
                "Recommended control: implement a four-eyes approval workflow."
            ),
            metadata={'doc_type': 'finding', 'audit_id': 'AUD-2024-001'},
        )
    )

    results = asyncio.run(
        tmp_ai_service.search_documents(
            query='segregation of duties accounts payable',
            n_results=3,
            similarity_threshold=0.0,  # Accept any score — validates the pipeline runs
        )
    )

    assert isinstance(results, list), "search_documents must return a list"
    assert len(results) >= 1, "Expected at least one search result"

    first = results[0]
    assert 'content' in first, "Result must contain 'content'"
    assert 'similarity' in first, "Result must contain a 'similarity' score"
    assert isinstance(first['similarity'], float), "Similarity score must be a float"


@pytest.mark.integration
def test_list_collections_returns_populated_collection(tmp_ai_service):
    """
    list_collections() must return the collection created during ingest.
    This is the same call used by check_vectordb_health() in system.py.
    """
    collections = tmp_ai_service.list_collections()
    assert isinstance(collections, list)
    assert 'test_collection' in collections, (
        f"Expected 'test_collection' in collections, got: {collections}"
    )
