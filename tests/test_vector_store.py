import tempfile
from pathlib import Path

import pytest

from core.config import Settings
from core.models import Chunk
from core.vector_store import VectorStore, _hash_embedding


@pytest.fixture
def temp_vector_db():
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            openai_api_key="test-key",
            vector_db_path=tmpdir,
            embedding_dim=384,
        )
        settings.ensure_dirs()
        yield VectorStore(settings)


@pytest.mark.asyncio
async def test_hash_embedding():
    embedding = _hash_embedding("test text", dim=384)
    assert len(embedding) == 384
    assert all(isinstance(x, float) for x in embedding)


@pytest.mark.asyncio
async def test_upsert_and_query(temp_vector_db):
    chunks = [
        Chunk(
            chunk_id="chunk1",
            text="The capital of France is Paris",
            source="geography.txt",
            page=1,
            position=0,
            doc_id="doc1",
        ),
        Chunk(
            chunk_id="chunk2",
            text="Python is a programming language",
            source="programming.txt",
            page=1,
            position=0,
            doc_id="doc2",
        ),
    ]

    await temp_vector_db.upsert_chunks(chunks)

    results = await temp_vector_db.query("France", n_results=1)
    assert len(results) > 0
    assert results[0].source == "geography.txt"
    assert results[0].score > 0


@pytest.mark.asyncio
async def test_query_empty_database(temp_vector_db):
    results = await temp_vector_db.query("nonexistent", n_results=5)
    assert isinstance(results, list)
