from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from fastapi import FastAPI, File, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from core.config import get_settings
from core.document_processing import compute_doc_id
from core.llm import LLMClient
from core.models import IngestionTask
from core.queue import RedisQueue
from core.rag import stream_rag_events
from core.vector_store import VectorStore


settings = get_settings()
app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url, "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def on_startup() -> None:
    app.state.queue = RedisQueue(settings)
    app.state.vector_store = VectorStore(settings)
    app.state.llm = LLMClient(settings)


@app.on_event("shutdown")
async def on_shutdown() -> None:
    if hasattr(app.state, "queue"):
        await app.state.queue.close()


@app.get("/health")
async def health() -> dict:
    redis_ok = await app.state.queue.ping()
    return {
        "status": "ok" if redis_ok else "degraded",
        "redis": "up" if redis_ok else "down",
        "vector_db_path": settings.vector_db_path,
        "timestamp": int(time.time()),
    }


@app.post("/ingest")
async def ingest_document(file: UploadFile = File(...)) -> dict:
    file_bytes = await file.read()
    if not file_bytes:
        return {"status": "error", "message": "Uploaded file is empty"}

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".md", ".pdf"}:
        return {"status": "error", "message": "Unsupported file type. Use .txt, .md, or .pdf"}

    doc_id = compute_doc_id(file_bytes, file.filename or "document")
    task_id = str(uuid.uuid4())
    file_path = Path(settings.upload_dir) / f"{task_id}_{file.filename}"
    file_path.write_bytes(file_bytes)

    task = IngestionTask(
        task_id=task_id,
        doc_id=doc_id,
        file_path=str(file_path),
        filename=file.filename or "uploaded_document",
        submitted_at=time.time(),
    )
    await app.state.queue.publish_task(task)

    return {
        "status": "accepted",
        "task_id": task_id,
        "doc_id": doc_id,
        "filename": file.filename,
        "message": "Document ingestion initiated",
    }


@app.websocket("/query")
async def query_websocket(websocket: WebSocket) -> None:
    await websocket.accept()

    try:
        while True:
            raw_message = await websocket.receive_text()
            payload = json.loads(raw_message)
            query = (payload.get("query") or "").strip()
            session_id = payload.get("session_id") or "anonymous"

            if not query:
                await websocket.send_json({"type": "error", "payload": "Query must not be empty"})
                continue

            await websocket.send_json(
                {
                    "type": "status",
                    "payload": {"session_id": session_id, "message": "stream_started"},
                }
            )

            async for event in stream_rag_events(query, app.state.vector_store, app.state.llm):
                await websocket.send_json(event)

    except WebSocketDisconnect:
        return
    except Exception as exc:
        await websocket.send_json({"type": "error", "payload": str(exc)})
