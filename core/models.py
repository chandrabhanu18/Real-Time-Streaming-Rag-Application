from dataclasses import dataclass


@dataclass(slots=True)
class Chunk:
    chunk_id: str
    text: str
    source: str
    page: int | None
    position: int
    doc_id: str


@dataclass(slots=True)
class SearchResult:
    chunk_id: str
    text: str
    source: str
    page: int | None
    score: float


@dataclass(slots=True)
class IngestionTask:
    task_id: str
    doc_id: str
    file_path: str
    filename: str
    submitted_at: float
    retries: int = 0
