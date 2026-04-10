from typing import TypedDict


class ChatGraphState(TypedDict, total=False):
    question: str
    top_k: int
    context: list[str]
    answer: str
    provider: str
