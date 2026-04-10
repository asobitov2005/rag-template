import hashlib
from abc import ABC, abstractmethod

from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_openai import OpenAIEmbeddings
from pydantic import SecretStr

from app.core.config import Settings


class EmbeddingService(ABC):
    @abstractmethod
    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    async def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError


class MockEmbeddingService(EmbeddingService):
    def __init__(self, dimensions: int = 64) -> None:
        self.dimensions = dimensions

    def _embed(self, text: str) -> list[float]:
        digest = hashlib.sha256(text.encode("utf-8")).digest()
        values = list(digest) * ((self.dimensions // len(digest)) + 1)
        return [round(value / 255, 6) for value in values[: self.dimensions]]

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    async def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class OpenAIEmbeddingService(EmbeddingService):
    def __init__(self, model: str, api_key: str, base_url: str | None = None) -> None:
        self.client = OpenAIEmbeddings(
            model=model,
            api_key=SecretStr(api_key),
            base_url=base_url,
        )

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self.client.aembed_documents(texts)

    async def embed_query(self, text: str) -> list[float]:
        return await self.client.aembed_query(text)


class GeminiEmbeddingService(EmbeddingService):
    def __init__(self, model: str, api_key: str) -> None:
        self.client = GoogleGenerativeAIEmbeddings(model=model, api_key=SecretStr(api_key))

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self.client.aembed_documents(texts)

    async def embed_query(self, text: str) -> list[float]:
        return await self.client.aembed_query(text)


def build_embedding_service(settings: Settings) -> EmbeddingService:
    provider = settings.embedding_provider.lower()

    if provider == "mock":
        return MockEmbeddingService()

    if provider == "openai":
        return OpenAIEmbeddingService(
            model=settings.embedding_model,
            api_key=settings.openai_api_key,
            base_url=settings.llm_base_url or None,
        )

    if provider == "gemini":
        return GeminiEmbeddingService(
            model=settings.embedding_model,
            api_key=settings.gemini_api_key,
        )

    raise ValueError(f"Unsupported embedding provider: {settings.embedding_provider}")
