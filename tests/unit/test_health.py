"""Health endpoint tests."""

from fastapi.testclient import TestClient

from app.main import app


def test_live_health() -> None:
    with TestClient(app) as client:
        response = client.get("/health/live")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ready_health_returns_checks() -> None:
    with TestClient(app) as client:
        response = client.get("/health/ready")
    # Without real backends running, ready should report degraded (503),
    # but the response shape is always the same.
    assert response.status_code in (200, 503)
    body = response.json()
    assert "status" in body
    assert "checks" in body
    assert "qdrant" in body["checks"]
    assert "rabbitmq" in body["checks"]
