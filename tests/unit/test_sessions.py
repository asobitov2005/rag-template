from fastapi.testclient import TestClient

from app.core.dependencies import get_session_service
from app.main import app
from app.services.session import SessionService


def test_session_crud_endpoints(client: TestClient) -> None:
    service = SessionService(ttl_minutes=60, max_messages=20)
    app.dependency_overrides[get_session_service] = lambda: service

    create_response = client.post("/v1/sessions")
    assert create_response.status_code == 201
    body = create_response.json()
    session_id = body["session_id"]
    assert body["messages"] == []

    get_response = client.get(f"/v1/sessions/{session_id}")
    assert get_response.status_code == 200
    assert get_response.json()["session_id"] == session_id

    delete_response = client.delete(f"/v1/sessions/{session_id}")
    assert delete_response.status_code == 204

    missing_response = client.get(f"/v1/sessions/{session_id}")
    assert missing_response.status_code == 404


