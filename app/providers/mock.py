from app.providers.base import LLMProvider


class MockProvider(LLMProvider):
    name = "mock"

    async def complete(self, prompt: str, context: list[str]) -> str:
        if not context:
            return f"Mock response: no indexed context yet. Question: {prompt}"
        context_preview = " | ".join(context[:3])
        return f"Mock response based on retrieved context: {context_preview}"
