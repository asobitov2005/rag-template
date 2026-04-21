from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.main import app


class _StartupBroker:
    async def declare_topology(self) -> None:
        return None

    async def close(self) -> None:
        return None


class _StartupSessions:
    async def initialize(self) -> None:
        return None

    async def close(self) -> None:
        return None


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    # Prevent test startup from waiting on a real RabbitMQ connection.
    monkeypatch.setattr("app.main.get_broker", lambda: _StartupBroker())
    monkeypatch.setattr("app.main.get_session_service", lambda: _StartupSessions())
    app.dependency_overrides.clear()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
