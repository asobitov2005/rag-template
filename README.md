# RAG Microservice

Production-oriented scaffold for a multi-provider RAG microservice built with FastAPI, LangGraph, RabbitMQ, Qdrant, Docker, and GitHub Actions.

## Stack

- FastAPI for HTTP APIs
- LangGraph for workflow orchestration
- RabbitMQ for inter-service messaging
- Qdrant for vector search
- LangSmith-ready tracing hooks
- Docker Compose for local and single-VM deployment

## Quick Start

1. Copy `.env.example` to `.env`
2. Start infrastructure:

```bash
cp .env.example .env
.venv/bin/uv sync --extra dev
docker compose up --build
```

3. Open the API docs:

```text
http://localhost:8000/docs
```

## Current Endpoints

- `GET /health/live`
- `GET /health/ready`
- `POST /v1/chat`
- `POST /v1/ingest`
- `POST /v1/sessions`
- `GET /v1/sessions/{session_id}`
- `DELETE /v1/sessions/{session_id}`

## Design Notes

- The provider layer is environment-driven.
- Supported provider targets in the scaffold: OpenAI, Anthropic, Gemini, xAI, and mock.
- Supported embedding targets in the scaffold: OpenAI, Gemini, and mock.
- The default `.env.example` runs in mock mode so you can boot and validate the stack before adding real API keys.
- Core retrieval is provider-agnostic and uses Qdrant.
- Provider-native file search can be added later behind feature flags.
- The worker process is isolated from the API process.
- RabbitMQ is used with a topic exchange and event routing keys, not only a single direct queue.
- External callers use HTTP.
- Service-to-service chat uses RabbitMQ directly.
- Worker-side failures use bounded retries before returning `failed` events.
- Ingest currently supports direct `content` text payloads; `source_uri`-only ingestion is not implemented yet.
- Chat supports session management via `session_id` with Postgres persistence in production.

## Session Storage

- Use `SESSION_BACKEND=postgres` for production.
- Point `SESSION_POSTGRES_URL` to your PostgreSQL instance.
- `SESSION_PG_MIN_POOL_SIZE` and `SESSION_PG_MAX_POOL_SIZE` tune pool throughput.
- `SESSION_TTL_MINUTES` controls expiry; expired sessions are cleaned automatically.

## RabbitMQ Contracts

- `document.received` -> consumed by the worker from `rag.ingest`
- `document.indexed` -> emitted by the worker after successful indexing
- `document.failed` -> emitted by the worker after retry exhaustion
- `chat.request` -> consumed by the worker from `rag.chat`
- `chat.completed` -> emitted or replied by the worker after successful chat processing
- `chat.failed` -> emitted or replied by the worker after retry exhaustion

## Recommended Next Steps

1. Add real embeddings and vector indexing.
2. Add auth and tenant isolation.
3. Add LangSmith datasets and evaluation workflows.
