from __future__ import annotations

import asyncio
import logging
import os

from core.config import get_settings
from core.document_processing import parse_and_chunk
from core.queue import RedisQueue
from core.vector_store import VectorStore


logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s - %(message)s",
)
logger = logging.getLogger("rag-worker")


async def process_queue() -> None:
    settings = get_settings()
    queue = RedisQueue(settings)
    vector_store = VectorStore(settings)

    logger.info("Worker started. Listening on queue '%s'", settings.redis_queue_key)

    while True:
        task = await queue.consume_task(timeout_seconds=5)
        if task is None:
            await asyncio.sleep(0.05)
            continue

        try:
            chunks = parse_and_chunk(task.file_path, task.doc_id, settings)
            await vector_store.upsert_chunks(chunks)
            logger.info(
                "Ingested task_id=%s filename=%s chunks=%s",
                task.task_id,
                task.filename,
                len(chunks),
            )
        except Exception as exc:
            logger.exception("Failed processing task_id=%s: %s", task.task_id, exc)
            if task.retries < 3:
                task.retries += 1
                await asyncio.sleep(0.5 * task.retries)
                await queue.publish_task(task)
            else:
                logger.error("Task %s exhausted retries", task.task_id)


def main() -> None:
    asyncio.run(process_queue())


if __name__ == "__main__":
    main()
