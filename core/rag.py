from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator

from core.llm import LLMClient
from core.vector_store import VectorStore


def _build_context(snippets: list[str], max_chars: int = 3000) -> str:
    context = "\n\n".join(snippets)
    return context[:max_chars]


async def stream_rag_events(
    query: str,
    vector_store: VectorStore,
    llm: LLMClient,
) -> AsyncIterator[dict]:
    started = time.perf_counter()
    citations_sent: set[tuple[str, int]] = set()
    extra_results_sent = False

    try:
        initial_results = await vector_store.query(query, n_results=2)
        extra_results_task = asyncio.create_task(vector_store.query(query, n_results=6))

        for res in initial_results:
            key = (res.source, res.page or 1)
            if key in citations_sent:
                continue
            citations_sent.add(key)
            yield {
                "type": "citation",
                "payload": {"source": res.source, "page": res.page, "score": round(res.score, 4)},
            }

        context_chunks = [result.text for result in initial_results]
        context = _build_context(context_chunks)

        first_token_sent = False
        token_count = 0
        async for token in llm.stream_answer(query, context):
            if not first_token_sent:
                ttfb_ms = int((time.perf_counter() - started) * 1000)
                yield {"type": "meta", "payload": {"ttfb_ms": ttfb_ms}}
                first_token_sent = True

            yield {"type": "token", "payload": token}
            token_count += 1

            if not extra_results_sent and extra_results_task.done():
                extra_results_sent = True
                extra_results = extra_results_task.result()
                for res in extra_results:
                    key = (res.source, res.page or 1)
                    if key in citations_sent:
                        continue
                    citations_sent.add(key)
                    yield {
                        "type": "citation",
                        "payload": {"source": res.source, "page": res.page, "score": round(res.score, 4)},
                    }

        if not extra_results_sent:
            extra_results = await extra_results_task
            for res in extra_results:
                key = (res.source, res.page or 1)
                if key in citations_sent:
                    continue
                citations_sent.add(key)
                yield {
                    "type": "citation",
                    "payload": {"source": res.source, "page": res.page, "score": round(res.score, 4)},
                }

        total_ms = int((time.perf_counter() - started) * 1000)
        yield {"type": "done", "payload": {"total_ms": total_ms, "tokens": token_count}}
    except Exception as exc:
        yield {"type": "error", "payload": str(exc)}
