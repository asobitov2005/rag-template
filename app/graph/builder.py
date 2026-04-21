from typing import Any

from langgraph.graph import END, START, StateGraph

from app.graph.state import ChatGraphState
from app.providers.base import LLMProvider
from app.retrieval.service import RetrievalService


def build_chat_graph(provider: LLMProvider, retrieval: RetrievalService) -> Any:
    graph = StateGraph(ChatGraphState)

    async def retrieve(state: ChatGraphState) -> ChatGraphState:
        context = await retrieval.search(state["question"], top_k=state.get("top_k"))
        return {"context": context}

    async def answer(state: ChatGraphState) -> ChatGraphState:
        response = await provider.complete(
            prompt=state["question"],
            context=state.get("context", []),
            history=state.get("history", []),
        )
        return {"answer": response, "provider": provider.name}

    graph.add_node("retrieve", retrieve)
    graph.add_node("answer", answer)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "answer")
    graph.add_edge("answer", END)
    return graph.compile()
