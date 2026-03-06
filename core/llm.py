from __future__ import annotations

import asyncio
from typing import AsyncIterator

from openai import AsyncOpenAI

from core.config import Settings


SYSTEM_PROMPT = (
    "You are a helpful assistant for retrieval-augmented generation. "
    "Answer only from provided context when possible, and be explicit when context is insufficient."
)


class LLMClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = AsyncOpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None

    async def stream_answer(self, query: str, context: str) -> AsyncIterator[str]:
        if self._client:
            async for token in self._stream_openai(query, context):
                yield token
            return

        async for token in self._stream_fallback(query, context):
            yield token

    async def _stream_openai(self, query: str, context: str) -> AsyncIterator[str]:
        stream = await self._client.chat.completions.create(
            model=self._settings.llm_model,
            stream=True,
            temperature=0.2,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": f"Question: {query}\n\nContext:\n{context}\n\nReturn a concise answer.",
                },
            ],
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content if chunk.choices else None
            if delta:
                yield delta

    async def _stream_fallback(self, query: str, context: str) -> AsyncIterator[str]:
        if context.strip():
            answer = (
                "Based on the indexed documents, here is the best available answer: "
                f"{query}. Key evidence: {context[:700]}"
            )
        else:
            answer = (
                "I could not find relevant indexed content yet. "
                "Please ingest documents or refine your question."
            )

        for token in answer.split(" "):
            await asyncio.sleep(0.01)
            yield token + " "
