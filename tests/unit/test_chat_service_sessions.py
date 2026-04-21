from typing import Any, cast

import pytest

from app.providers.base import LLMProvider
from app.schemas.chat import ChatRequest
from app.services.chat import ChatService
from app.services.session import SessionService


class _FakeProvider(LLMProvider):
    name = "mock"

    async def complete(
        self,
        prompt: str,
        context: list[str],
        history: list[dict[str, str]] | None = None,
    ) -> str:
        return "ok"


class _FakeRetrievalService:
    pass


class _FakeGraph:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    async def ainvoke(self, state: dict[str, object]) -> dict[str, object]:
        self.calls.append(state)
        return {"answer": "ok", "context": ["ctx"], "provider": "mock"}


@pytest.mark.asyncio
async def test_chat_service_persists_and_reuses_session_history() -> None:
    graph = _FakeGraph()
    sessions = SessionService(ttl_minutes=60, max_messages=20)
    service = ChatService(
        provider=_FakeProvider(),
        retrieval=cast(Any, _FakeRetrievalService()),
        graph=cast(Any, graph),
        sessions=sessions,
    )

    first = await service.run(ChatRequest(message="Birinchi savol"))
    second = await service.run(ChatRequest(message="Ikkinchi savol", session_id=first.session_id))

    assert second.session_id == first.session_id
    assert len(graph.calls) == 2
    assert isinstance(graph.calls[1]["history"], list)
    assert len(graph.calls[1]["history"]) >= 3

    stored = await sessions.get_session(first.session_id)
    assert stored is not None
    assert len(stored.messages) == 4
