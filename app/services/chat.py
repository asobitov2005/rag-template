from typing import Any

import structlog

from app.providers.base import LLMProvider
from app.retrieval.service import RetrievalService
from app.schemas.chat import ChatRequest, ChatResponse

logger = structlog.get_logger(__name__)


class ChatService:
    def __init__(
        self,
        provider: LLMProvider,
        retrieval: RetrievalService,
        graph: Any,
    ) -> None:
        self.provider = provider
        self.retrieval = retrieval
        self.graph = graph

    async def run(self, payload: ChatRequest) -> ChatResponse:
        logger.info(
            "chat.run.start",
            provider=self.provider.name,
            top_k=payload.top_k,
            message_length=len(payload.message),
        )
        result = await self.graph.ainvoke(
            {"question": payload.message, "top_k": payload.top_k}
        )
        response = ChatResponse(
            provider=result.get("provider", self.provider.name),
            answer=result["answer"],
            context=result.get("context", []),
        )
        logger.info(
            "chat.run.completed",
            provider=response.provider,
            context_size=len(response.context),
        )
        return response
