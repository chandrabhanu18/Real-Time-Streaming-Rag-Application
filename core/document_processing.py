from __future__ import annotations

import hashlib
from pathlib import Path

from pypdf import PdfReader

from core.config import Settings
from core.models import Chunk


def _split_text(text: str, max_chars: int, overlap: int) -> list[str]:
    if not text:
        return []

    chunks: list[str] = []
    start = 0
    text_len = len(text)

    while start < text_len:
        end = min(start + max_chars, text_len)
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= text_len:
            break
        start = max(0, end - overlap)

    return chunks


def _read_pdf(path: Path) -> list[tuple[int, str]]:
    reader = PdfReader(str(path))
    pages: list[tuple[int, str]] = []
    for page_number, page in enumerate(reader.pages, start=1):
        content = (page.extract_text() or "").strip()
        if content:
            pages.append((page_number, content))
    return pages


def _read_text(path: Path) -> list[tuple[int, str]]:
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
        return []
    return [(1, text)]


def compute_doc_id(file_bytes: bytes, filename: str) -> str:
    digest = hashlib.sha256(file_bytes).hexdigest()
    return f"{filename}-{digest[:16]}"


def parse_and_chunk(file_path: str, doc_id: str, settings: Settings) -> list[Chunk]:
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix == ".pdf":
        pages = _read_pdf(path)
    else:
        pages = _read_text(path)

    chunks: list[Chunk] = []
    position = 0
    for page_number, content in pages:
        pieces = _split_text(content, settings.max_chunk_chars, settings.chunk_overlap_chars)
        for piece in pieces:
            chunk_hash = hashlib.sha1(f"{doc_id}:{position}:{piece[:64]}".encode("utf-8")).hexdigest()[:16]
            chunks.append(
                Chunk(
                    chunk_id=f"{doc_id}:{chunk_hash}",
                    text=piece,
                    source=path.name,
                    page=page_number,
                    position=position,
                    doc_id=doc_id,
                )
            )
            position += 1

    return chunks
