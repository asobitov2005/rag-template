from typing import Any

import structlog

from app.providers.base import LLMProvider
from app.retrieval.service import RetrievalService
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.session import SessionService

logger = structlog.get_logger(__name__)


class ChatService:
    def __init__(
        self,
        provider: LLMProvider,
        retrieval: RetrievalService,
        graph: Any,
        sessions: SessionService,
    ) -> None:
        self.provider = provider
        self.retrieval = retrieval
        self.graph = graph
        self.sessions = sessions

    async def run(self, payload: ChatRequest) -> ChatResponse:
        session = await self.sessions.ensure_session(payload.session_id)
        await self.sessions.append_message(
            session_id=session.session_id,
            role="user",
            content=payload.message,
        )
        history = await self.sessions.build_history(session_id=session.session_id)
        logger.info(
            "chat.run.start",
            provider=self.provider.name,
            top_k=payload.top_k,
            message_length=len(payload.message),
            session_id=session.session_id,
        )
        result = await self.graph.ainvoke(
            {
                "question": payload.message,
                "top_k": payload.top_k,
                "history": history,
            }
        )
        response = ChatResponse(
            provider=result.get("provider", self.provider.name),
            answer=result["answer"],
            context=result.get("context", []),
            session_id=session.session_id,
        )
        await self.sessions.append_message(
            session_id=session.session_id,
            role="assistant",
            content=response.answer,
        )
        logger.info(
            "chat.run.completed",
            provider=response.provider,
            context_size=len(response.context),
            session_id=response.session_id,
        )
        return response
