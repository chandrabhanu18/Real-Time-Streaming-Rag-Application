import tempfile

import pytest

from core.config import Settings
from core.llm import LLMClient
from core.models import Chunk
from core.rag import stream_rag_events
from core.vector_store import VectorStore


@pytest.fixture
def temp_vector_db():
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            openai_api_key=None,
            vector_db_path=tmpdir,
            embedding_dim=384,
        )
        settings.ensure_dirs()
        yield VectorStore(settings)


@pytest.mark.asyncio
async def test_stream_rag_events_with_context(temp_vector_db):
    settings = Settings(openai_api_key=None)
    llm = LLMClient(settings)

    chunk = Chunk(
        chunk_id="chunk1",
        text="The answer is 42",
        source="guide.txt",
        page=5,
        position=0,
        doc_id="doc1",
    )
    await temp_vector_db.upsert_chunks([chunk])

    events = []
    async for event in stream_rag_events("what is the answer", temp_vector_db, llm):
        events.append(event)

    event_types = [e["type"] for e in events]
    assert "token" in event_types
    assert "done" in event_types
    assert any(e["type"] == "citation" for e in events)


@pytest.mark.asyncio
async def test_stream_rag_error_handling(temp_vector_db):
    settings = Settings(openai_api_key=None)
    llm = LLMClient(settings)

    events = []
    async for event in stream_rag_events("test", temp_vector_db, llm):
        events.append(event)

    assert len(events) > 0
    assert events[-1]["type"] in {"done", "error"}
