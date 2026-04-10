from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

from app.providers.base import LLMProvider


def _stringify_content(content: object) -> str:
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "\n".join(parts)

    return str(content)


class LangChainChatProvider(LLMProvider):
    def __init__(
        self,
        name: str,
        model_client: ChatOpenAI | ChatAnthropic | ChatGoogleGenerativeAI,
    ) -> None:
        self.name = name
        self.model_client = model_client

    async def complete(self, prompt: str, context: list[str]) -> str:
        context_block = "\n\n".join(context) if context else "No retrieval context provided."
        message = (
            "You are a precise enterprise RAG assistant.\n"
            "Use the provided context when it is relevant.\n\n"
            f"Context:\n{context_block}\n\n"
            f"Question:\n{prompt}"
        )
        response = await self.model_client.ainvoke(message)
        return _stringify_content(response.content)
