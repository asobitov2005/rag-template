"""Health endpoint tests."""

import pytest
from fastapi.testclient import TestClient


class _HealthyQdrantClient:
    async def get_collections(self) -> dict[str, list[object]]:
        return {"collections": []}


class _HealthyStore:
    client = _HealthyQdrantClient()


class _HealthyRetrievalService:
    store = _HealthyStore()


class _HealthyConnection:
    is_closed = False


class _HealthyBroker:
    async def connect(self) -> _HealthyConnection:
        return _HealthyConnection()


def test_live_health(client: TestClient) -> None:
    response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_health_returns_ok_when_dependencies_healthy(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "app.api.routes.health.get_retrieval_service",
        lambda: _HealthyRetrievalService(),
    )
    monkeypatch.setattr("app.api.routes.health.get_broker", lambda: _HealthyBroker())
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"qdrant": "ok", "rabbitmq": "ok"}}
