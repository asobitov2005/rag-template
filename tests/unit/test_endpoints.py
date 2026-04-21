"""Chat and ingest endpoint tests."""

from fastapi.testclient import TestClient

from app.core.dependencies import get_chat_service, get_ingest_service
from app.main import app
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.ingest import IngestRequest, IngestResponse


class _FakeChatService:
    async def run(self, payload: ChatRequest) -> ChatResponse:
        return ChatResponse(
            provider="mock",
            answer=f"echo: {payload.message}",
            context=["doc-1"],
            session_id=payload.session_id or "sess-1",
        )


class _FakeIngestService:
    async def enqueue(self, payload: IngestRequest) -> IngestResponse:
        return IngestResponse(
            status="queued",
            document_id=payload.document_id,
            queue="rag.ingest",
            event_id="evt-123",
        )


def test_chat_endpoint_returns_response(client: TestClient) -> None:
    app.dependency_overrides[get_chat_service] = lambda: _FakeChatService()
    response = client.post("/v1/chat", json={"message": "Salom", "top_k": 3})
    assert response.status_code == 200
    assert response.json() == {
        "provider": "mock",
        "answer": "echo: Salom",
        "context": ["doc-1"],
        "session_id": "sess-1",
    }


def test_chat_endpoint_keeps_provided_session_id(client: TestClient) -> None:
    app.dependency_overrides[get_chat_service] = lambda: _FakeChatService()
    response = client.post(
        "/v1/chat",
        json={"message": "Yangi savol", "session_id": "sess-99"},
    )
    assert response.status_code == 200
    assert response.json()["session_id"] == "sess-99"


def test_ingest_endpoint_queues_document(client: TestClient) -> None:
    app.dependency_overrides[get_ingest_service] = lambda: _FakeIngestService()
    response = client.post(
        "/v1/ingest",
        json={"document_id": "doc-1", "content": "Some content", "metadata": {"tenant": "acme"}},
    )
    assert response.status_code == 202
    assert response.json() == {
        "status": "queued",
        "document_id": "doc-1",
        "queue": "rag.ingest",
        "event_id": "evt-123",
    }


def test_ingest_endpoint_rejects_source_uri_only_payload(client: TestClient) -> None:
    app.dependency_overrides[get_ingest_service] = lambda: _FakeIngestService()
    response = client.post("/v1/ingest", json={"document_id": "doc-2", "source_uri": "s3://bucket/file"})
    assert response.status_code == 422
