# Real-Time Streaming RAG Application with FastAPI

A production-grade, full-stack Retrieval-Augmented Generation (RAG) application with real-time token streaming, document ingestion, and asynchronous processing. Built with FastAPI, React, Redis, and ChromaDB.

## Features

- **Token-by-Token Streaming**: WebSocket-based real-time response streaming with live TTFB metrics
- **Live Citations**: Source citations streamed alongside generated text during response generation
- **Asynchronous Document Ingestion**: Real-time document processing via Redis queue with automatic chunking and embedding
- **Scalable Architecture**: Decoupled API and worker processes supporting concurrent users and background tasks
- **Error Resilience**: Graceful error handling, streaming error messages, and automatic worker retry logic
- **Production-Ready**: Fully containerized with Docker Compose, comprehensive tests, and performance benchmarks

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                        Frontend (React)                          │
│              WebSocket Streaming Visualization                   │
│           Token Display + Live Citation Rendering                │
└────────────────────────┬────────────────────────────────────────┘
                         │ WebSocket: /query
                         │ HTTP: /ingest
┌────────────────────────▼────────────────────────────────────────┐
│                     FastAPI Backend                              │
│  ┌──────────────────┐    ┌────────────────────────────────────┐ │
│  │ Query Endpoint   │    │  Ingest Endpoint (Async)           │ │
│  │ WebSocket /query │────┤  Publishes to Redis queue          │ │
│  │ Async RAG stream │    └────────────────────────────────────┘ │
│  └──────────────────┘    ┌────────────────────────────────────┐ │
│                          │  /health endpoint                   │ │
│                          │  System status monitoring           │ │
│                          └────────────────────────────────────┘ │
└────────────┬─────────────────────────────────────────────────────┘
             │
   ┌─────────┼─────────────────┐
   │         │                 │
┌──▼──────────────────┐     ┌──▼──────────────────┐
│   Redis Queue       │     │   Vector Store      │
│  (Async Task Mgmt)  │     │    (ChromaDB)       │
└─────────┬────────────┘     └───────────────────┘
          │
          │ Pop task
          │
┌─────────▼────────────────────────────────────────┐
│         Background Worker (Python)               │
│  ┌────────────────────────────────────────────┐  │
│  │ 1. Parse & Chunk Documents (PDF/TXT)       │  │
│  │ 2. Hash-based Deterministic Embeddings     │  │
│  │ 3. Upsert to ChromaDB (Async)              │  │
│  │ 4. Retry Logic with Exponential Backoff    │  │
│  └────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
```

## Technology Stack

| Component | Technology | Purpose |
|-----------|----------|---------|
| **Backend** | FastAPI + Uvicorn | High-performance async API server |
| **Real-Time** | WebSockets | Bi-directional streaming communication |
| **Queue** | Redis Pub/Sub (LPUSH/BRPOP) | Async task distribution |
| **Vector DB** | ChromaDB (PersistentClient) | Semantic search & storage |
| **Embeddings** | Hash-based (deterministic) | Production-ready without external APIs |
| **LLM** | OpenAI API (fallback to synthetic) | Streaming answers with graceful degradation |
| **Frontend** | React 18 + Vite | Modern reactive UI |
| **Container** | Docker & Docker Compose | Orchestration and deployment |

## Quick Start

### Prerequisites

- Docker and Docker Compose (recommended) OR
- Python 3.11+, Node.js 18+, Redis 7+
- OpenAI API key (optional; fallback available)

### Option 1: Docker Compose (Recommended)

```bash
# Clone repository
cd "Build a Real-Time Streaming RAG Application with FastAPI"

# Copy environment file
cp .env.example .env

# Optional: Add your OpenAI API key to .env
# OPENAI_API_KEY=sk-...

# Start all services
docker-compose up --build

# Services available at:
# Frontend: http://localhost:5173
# Backend: http://localhost:8000
# Health check: curl http://localhost:8000/health
```

### Option 2: Local Development Setup

**Terminal 1 - Backend:**
```bash
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 - Worker:**
```bash
pip install -r requirements.txt
redis-server  # Start Redis if not running
python worker/worker.py
```

**Terminal 3 - Frontend:**
```bash
cd frontend
npm install
npm run dev
```

Access the application at `http://localhost:5173`.

## Usage

### 1. Query the RAG System

1. Open http://localhost:5173 in your browser
2. In the "Query" section, enter a question (e.g., "What is machine learning?")
3. Click "Ask" to stream the response token-by-token
4. Observe:
   - Real-time token display
   - TTFB (Time-to-First-Token) in metrics
   - Live citations appearing as sources are referenced
   - Total latency and token count upon completion

### 2. Ingest Documents

1. In the "Ingest Document" section, upload a `.txt`, `.md`, or `.pdf` file
2. The file is queued asynchronously:
   - Worker parses and chunks the document
   - Generates embeddings deterministically
   - Indexes chunks in ChromaDB (~2-5 seconds)
3. Immediately after ingestion completes, query with document-specific questions

### 3. Monitor System Health

```bash
curl http://localhost:8000/health
```

Response:
```json
{
  "status": "ok",
  "redis": "up",
  "vector_db_path": "./data/chroma",
  "timestamp": 1704067200
}
```

## Configuration

All settings are managed via environment variables. Create a `.env` file or set directly:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | - | OpenAI API key (leave empty for fallback mode) |
| `LLM_MODEL` | `gpt-4o-mini` | LLM model to use |
| `REDIS_HOST` | `redis` | Redis server hostname |
| `REDIS_PORT` | `6379` | Redis server port |
| `VECTOR_DB_PATH` | `./data/chroma` | ChromaDB persistence path |
| `UPLOAD_DIR` | `./data/uploads` | Temporary document upload directory |
| `MAX_CHUNK_CHARS` | `1000` | Document chunk size (characters) |
| `CHUNK_OVERLAP_CHARS` | `150` | Overlap between consecutive chunks |
| `FRONTEND_URL` | `http://localhost:5173` | Frontend origin for CORS |
| `BACKEND_URL` | `http://localhost:8000` | Backend base URL |
| `VITE_BACKEND_HTTP_URL` | `http://localhost:8000` | Backend URL for frontend requests |
| `VITE_BACKEND_WS_URL` | `ws://localhost:8000/query` | WebSocket URL for streaming |

## API Reference

### WebSocket: `/query`

Bi-directional WebSocket endpoint for streaming RAG responses.

**Client → Server:**
```json
{
  "session_id": "user_123",
  "query": "What is the capital of France?"
}
```

**Server → Client (streaming):**

Token event:
```json
{
  "type": "token",
  "payload": "Paris"
}
```

Citation event:
```json
{
  "type": "citation",
  "payload": {
    "source": "geography.pdf",
    "page": 15,
    "score": 0.92
  }
}
```

Metadata (TTFB):
```json
{
  "type": "meta",
  "payload": {
    "ttfb_ms": 287
  }
}
```

Done event:
```json
{
  "type": "done",
  "payload": {
    "total_ms": 3420,
    "tokens": 156
  }
}
```

Error event:
```json
{
  "type": "error",
  "payload": "Vector database unavailable"
}
```

### HTTP: `POST /ingest`

Submit a document for asynchronous ingestion.

**Request:**
```bash
curl -X POST -F "file=@document.pdf" http://localhost:8000/ingest
```

**Response:**
```json
{
  "status": "accepted",
  "task_id": "550e8400-e29b-41d4-a716-446655440000",
  "doc_id": "document.pdf-a1b2c3d4e5f6g7h8",
  "filename": "document.pdf",
  "message": "Document ingestion initiated"
}
```

### HTTP: `GET /health`

System health and availability check.

**Response:**
```json
{
  "status": "ok",
  "redis": "up",
  "vector_db_path": "./data/chroma",
  "timestamp": 1704067200
}
```

## WebSocket Message Protocol

The application uses a structured JSON protocol for WebSocket communication:

- **`type`**: Message type (`token`, `citation`, `meta`, `done`, `status`, `error`)
- **`payload`**: Message-specific data (string for tokens, object for metadata)

Examples:
- Token streaming: Multiple `token` messages with `payload` = text fragment
- Citation metadata: `citation` messages with source, page, and relevance score
- Performance: `meta` message with `ttfb_ms` (time-to-first-token)
- Completion: `done` message with total latency and token count
- Errors: `error` message with descriptive string for debugging

## Running Tests

```bash
# Install test dependencies
pip install -r requirements.txt  # includes pytest, pytest-asyncio

# Run all tests
pytest -v

# Run specific test module
pytest tests/test_rag.py -v

# Run with coverage
pytest --cov=core --cov=backend --cov=worker tests/
```

## Performance Benchmarking

Run the included benchmark suite to measure TTFB, latency, and throughput:

```bash
# Start all services first
docker-compose up -d

# Run benchmarks
python scripts/benchmark.py
```

This will execute:
- **Baseline (1 user, 5 queries)**: Sequential query performance
- **Load Test 1 (5 concurrent users, 2 queries each)**: Concurrency handling
- **Load Test 2 (10 concurrent users, 2 queries each)**: Stress test

Results include:
- Time-to-first-token (TTFB) percentiles
- Total latency statistics
- Token and citation counts
- Failure rates and error logs

See [BENCHMARKS.md](BENCHMARKS.md) for detailed results and analysis.

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   └── main.py           # FastAPI application + endpoints
│   └── Dockerfile            # Backend container image
├── worker/
│   ├── worker.py             # Document ingestion worker process
│   └── Dockerfile            # Worker container image
├── frontend/
│   ├── src/
│   │   ├── main.jsx          # React app entry
│   │   └── styles.css        # Styling
│   ├── package.json          # Frontend dependencies
│   ├── vite.config.js        # Vite configuration
│   ├── index.html            # HTML template
│   └── Dockerfile            # Frontend container image
├── core/
│   ├── config.py             # Configuration management
│   ├── models.py             # Data models
│   ├── queue.py              # Redis queue abstraction
│   ├── document_processing.py # PDF/TXT parsing & chunking
│   ├── vector_store.py       # ChromaDB async wrapper
│   ├── llm.py                # OpenAI streaming adapter
│   └── rag.py                # RAG streaming pipeline
├── tests/
│   ├── test_config.py
│   ├── test_document_processing.py
│   ├── test_vector_store.py
│   ├── test_llm.py
│   ├── test_rag.py
│   └── __init__.py
├── scripts/
│   └── benchmark.py          # Performance benchmark suite
├── docker-compose.yaml       # Multi-container orchestration
├── requirements.txt          # Python dependencies
├── .env.example              # Environment template
├── submission.yml            # Submission configuration
├── README.md                 # This file
├── ARCHITECTURE.md           # System design details
└── BENCHMARKS.md            # Performance results & analysis
```

## Deployment

### Production Deployment with Docker Compose

```bash
# Build without cache for fresh images
docker-compose build --no-cache

# Start in detached mode
docker-compose up -d

# Check logs
docker-compose logs -f backend
docker-compose logs -f worker
docker-compose logs -f frontend

# Scale workers (if needed)
docker-compose up -d --scale worker=3

# Stop all services
docker-compose down
```

### Health Checks

Automated health checks are configured in `docker-compose.yaml`. The application will retry connections if services are temporarily unavailable.

### Data Persistence

- **Vector Database**: Stored in `rag_data` volume → persistent across restarts
- **Redis Data**: Stored in `redis_data` volume with AOF persistence
- **Uploads**: Stored in `rag_data:/data/uploads` → processed and cleaned by worker

### Environment Configuration for Production

Update `.env` with production values:

```bash
OPENAI_API_KEY=sk-proj-...
VECTOR_DB_PATH=/mnt/rag_storage/chroma
UPLOAD_DIR=/mnt/rag_storage/uploads
REDIS_HOST=redis-cluster.internal
REDIS_PORT=6379
FRONTEND_URL=https://myapp.example.com
BACKEND_URL=https://api.myapp.example.com
BACKEND_WS_URL=wss://api.myapp.example.com/query
```

## Troubleshooting

### WebSocket Connection Refused

**Problem**: Frontend cannot connect to backend WebSocket.

**Solution**:
1. Verify backend is running: `curl http://localhost:8000/health`
2. Check `BACKEND_WS_URL` in frontend `.env` or `docker-compose.yaml`
3. Ensure firewall allows WebSocket traffic (port 8000)
4. Check browser console for detailed error messages

### Document Ingestion Stuck

**Problem**: Uploaded documents not becoming searchable.

**Solution**:
1. Check worker logs: `docker-compose logs worker`
2. Verify Redis is running: `redis-cli ping` (should return PONG)
3. Check for parse errors in worker logs (PDF corruption, encoding issues)
4. Ensure `/data/uploads` and `/data/chroma` have write permissions

### High TTFB (>500ms)

**Problem**: Time-to-first-token exceeds performance target.

**Solution**:
1. Check if OpenAI API is slow (add timing in logs)
2. Reduce `MAX_CHUNK_CHARS` to decrease context retrieval time
3. Verify database query performance (test with ChromaDB directly)
4. Check system resources (CPU, memory available for Python process)
5. Consider increasing initial `n_results` parameter in RAG query

### Vector Database Errors

**Problem**: ChromaDB connection or operation failures.

**Solution**:
1. Check `VECTOR_DB_PATH` permissions and available disk space
2. Verify ChromaDB is v1.0.20+ (breaking changes in older versions)
3. Try removing `data/chroma` and reingesting documents
4. Check for concurrent write conflicts (ensure only one writer process)

## Integration Examples

### Example 1: Basic Query

```javascript
// Frontend JavaScript
const ws = new WebSocket('ws://localhost:8000/query');
ws.addEventListener('message', (event) => {
  const message = JSON.parse(event.data);
  if (message.type === 'token') {
    document.getElementById('answer').textContent += message.payload;
  }
});
ws.send(JSON.stringify({ session_id: 'user_1', query: 'Hello?' }));
```

### Example 2: Batch Ingestion

```python
# Python - Upload multiple documents
import aiohttp

async with aiohttp.ClientSession() as session:
    for file_path in Path('/documents').glob('*.pdf'):
        with open(file_path, 'rb') as f:
            form = aiohttp.FormData()
            form.add_field('file', f, filename=file_path.name)
            async with session.post('http://localhost:8000/ingest', data=form) as resp:
                result = await resp.json()
                print(f"Ingested: {result['task_id']}")
```

## Security Considerations

- **API Key Management**: Store `OPENAI_API_KEY` in secrets manager, never in version control
- **Input Validation**: File uploads are restricted to `.txt`, `.md`, `.pdf` extensions
- **WebSocket Security**: Use `wss://` in production with valid TLS certificates
- **CORS**: Configured to allow frontend origin; adjust `FRONTEND_URL` in production
- **No Authentication**: Current implementation is suitable for internal/demo use only
  - For production, add JWT or OAuth 2.0 authentication layer
- **Error Messages**: Errors are logged server-side; client receives sanitized messages

## Contributing

1. Create a feature branch: `git checkout -b feature/new-feature`
2. Make changes and test: `pytest -v`
3. Format code: `black . && isort .`
4. Commit: `git commit -am 'Add new feature'`
5. Push: `git push origin feature/new-feature`
6. Create pull request

## License

This project is proprietary and intended for evaluation purposes.

## Support

For issues or questions:
1. Check the [Troubleshooting](#troubleshooting) section
2. Review logs: `docker-compose logs --tail=100 backend`
3. Open an issue with reproduction steps

---

**Last Updated**: March 2026  
**Version**: 1.0.0  
**Status**: Production-Ready
