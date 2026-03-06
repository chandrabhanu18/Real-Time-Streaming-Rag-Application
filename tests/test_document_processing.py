import tempfile
from pathlib import Path

import pytest

from core.config import Settings
from core.document_processing import compute_doc_id, parse_and_chunk


def test_compute_doc_id():
    content = b"Hello world"
    filename = "test.txt"
    doc_id1 = compute_doc_id(content, filename)
    doc_id2 = compute_doc_id(content, filename)
    assert doc_id1 == doc_id2
    assert "test.txt" in doc_id1


def test_parse_and_chunk_text():
    settings = Settings(
        openai_api_key="test-key",
        max_chunk_chars=100,
        chunk_overlap_chars=10,
    )

    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.txt"
        file_path.write_text("This is a test document. " * 20)

        chunks = parse_and_chunk(str(file_path), "test-doc-id", settings)

        assert len(chunks) > 0
        for chunk in chunks:
            assert len(chunk.text) > 0
            assert chunk.source == "test.txt"
            assert chunk.doc_id == "test-doc-id"
            assert chunk.page == 1


def test_text_chunking_overlap(monkeypatch):
    monkeypatch.setenv("MAX_CHUNK_CHARS", "50")
    monkeypatch.setenv("CHUNK_OVERLAP_CHARS", "10")
    settings = Settings(openai_api_key="test-key")

    with tempfile.TemporaryDirectory() as tmpdir:
        file_path = Path(tmpdir) / "test.txt"
        content = "ABCDEF" * 40
        file_path.write_text(content)

        chunks = parse_and_chunk(str(file_path), "test-doc-id", settings)
        assert len(chunks) >= 2
