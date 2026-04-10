from langchain_anthropic import ChatAnthropic
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.core.config import Settings
from app.providers.base import LLMProvider
from app.providers.langchain_chat import LangChainChatProvider
from app.providers.mock import MockProvider


def build_provider(settings: Settings) -> LLMProvider:
    provider = settings.llm_provider.lower()

    if provider == "mock":
        return MockProvider()

    if provider == "openai":
        return LangChainChatProvider(
            name="openai",
            model_client=ChatOpenAI(
                model=settings.llm_model,
                api_key=SecretStr(settings.openai_api_key),
                base_url=settings.llm_base_url or None,
            ),
        )

    if provider == "anthropic":
        return LangChainChatProvider(
            name="anthropic",
            model_client=ChatAnthropic(
                model_name=settings.llm_model,
                api_key=SecretStr(settings.anthropic_api_key),
                timeout=None,
                stop=None,
            ),
        )

    if provider == "gemini":
        return LangChainChatProvider(
            name="gemini",
            model_client=ChatGoogleGenerativeAI(
                model=settings.llm_model,
                google_api_key=settings.gemini_api_key,
            ),
        )

    if provider == "xai":
        return LangChainChatProvider(
            name="xai",
            model_client=ChatOpenAI(
                model=settings.llm_model,
                api_key=SecretStr(settings.xai_api_key),
                base_url=settings.llm_base_url or "https://api.x.ai/v1",
            ),
        )

    raise ValueError(f"Unsupported provider: {settings.llm_provider}")
