from app.providers.base import LLMProvider


class MockProvider(LLMProvider):
    name = "mock"

    async def complete(
        self,
        prompt: str,
        context: list[str],
        history: list[dict[str, str]] | None = None,
    ) -> str:
        history_note = ""
        if history:
            history_note = f" (session turns: {len(history)})"
        if not context:
            return f"Mock response{history_note}: no indexed context yet. Question: {prompt}"
        context_preview = " | ".join(context[:3])
        return f"Mock response{history_note} based on retrieved context: {context_preview}"
