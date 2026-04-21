from typing import TypedDict


class ChatGraphState(TypedDict, total=False):
    question: str
    top_k: int
    history: list[dict[str, str]]
    context: list[str]
    answer: str
    provider: str
