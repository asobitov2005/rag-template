from app.providers.base import LLMProvider
from app.retrieval.service import RetrievalService
from app.schemas.chat import ChatRequest, ChatResponse


class ChatService:
    def __init__(self, provider: LLMProvider, retrieval: RetrievalService, graph) -> None:
        self.provider = provider
        self.retrieval = retrieval
        self.graph = graph

    async def run(self, payload: ChatRequest) -> ChatResponse:
        result = await self.graph.ainvoke({"question": payload.message, "top_k": payload.top_k})
        return ChatResponse(
            provider=result.get("provider", self.provider.name),
            answer=result["answer"],
            context=result.get("context", []),
        )
