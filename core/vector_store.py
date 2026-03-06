from __future__ import annotations

import asyncio
import hashlib
import math
import re

import chromadb
import numpy as np

from core.config import Settings
from core.models import Chunk, SearchResult


TOKEN_REGEX = re.compile(r"\w+")


def _hash_embedding(text: str, dim: int) -> list[float]:
    vector = np.zeros(dim, dtype=np.float32)
    tokens = TOKEN_REGEX.findall(text.lower())
    if not tokens:
        return vector.tolist()

    for token in tokens:
        digest = hashlib.sha1(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        weight = 1.0 + (digest[5] / 255.0)
        vector[index] += sign * weight

    norm = math.sqrt(float(np.dot(vector, vector)))
    if norm > 0:
        vector = vector / norm
    return vector.tolist()


class VectorStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = chromadb.PersistentClient(path=settings.vector_db_path)
        self._collection = self._client.get_or_create_collection(name=settings.vector_collection_name)
        self._write_lock = asyncio.Lock()

    async def upsert_chunks(self, chunks: list[Chunk]) -> None:
        if not chunks:
            return

        ids = [chunk.chunk_id for chunk in chunks]
        documents = [chunk.text for chunk in chunks]
        embeddings = [_hash_embedding(chunk.text, self._settings.embedding_dim) for chunk in chunks]
        metadatas = [
            {
                "source": chunk.source,
                "page": chunk.page or 1,
                "position": chunk.position,
                "doc_id": chunk.doc_id,
            }
            for chunk in chunks
        ]

        async with self._write_lock:
            await asyncio.to_thread(
                self._collection.upsert,
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas,
            )

    async def query(self, query_text: str, n_results: int = 6) -> list[SearchResult]:
        query_embedding = _hash_embedding(query_text, self._settings.embedding_dim)
        result = await asyncio.to_thread(
            self._collection.query,
            query_embeddings=[query_embedding],
            n_results=n_results,
            include=["documents", "metadatas", "distances"],
        )

        docs = result.get("documents", [[]])[0]
        metadatas = result.get("metadatas", [[]])[0]
        distances = result.get("distances", [[]])[0]
        ids = result.get("ids", [[]])[0]

        out: list[SearchResult] = []
        for chunk_id, text, metadata, distance in zip(ids, docs, metadatas, distances):
            score = 1.0 / (1.0 + float(distance or 0.0))
            out.append(
                SearchResult(
                    chunk_id=chunk_id,
                    text=text,
                    source=str(metadata.get("source", "unknown")),
                    page=int(metadata.get("page", 1)) if metadata else 1,
                    score=score,
                )
            )
        return out
