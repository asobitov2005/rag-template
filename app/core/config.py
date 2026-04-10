from functools import lru_cache
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "staging", "production"]
ProviderName = Literal["mock", "openai", "anthropic", "gemini", "xai"]
EmbeddingProviderName = Literal["mock", "openai", "gemini"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "rag-microservice"
    app_env: AppEnv = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    llm_provider: ProviderName = "mock"
    llm_model: str = "gpt-5-mini"
    llm_base_url: str = ""
    embedding_provider: EmbeddingProviderName = "mock"
    embedding_model: str = "text-embedding-3-small"

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    xai_api_key: str = ""

    langsmith_api_key: str = ""
    langsmith_tracing: bool = False
    langsmith_project: str = "rag-microservice"

    qdrant_url: str = "http://qdrant:6333"
    qdrant_collection: str = "documents"

    rabbitmq_url: str = "amqp://guest:guest@rabbitmq:5672/"
    rabbitmq_exchange: str = "rag.events"
    rabbitmq_ingest_queue: str = "rag.ingest"
    rabbitmq_ingest_routing_key: str = "document.received"
    rabbitmq_chat_queue: str = "rag.chat"
    rabbitmq_chat_routing_key: str = "chat.request"
    worker_max_retries: int = Field(default=3, ge=0, le=10)

    default_top_k: int = Field(default=5, ge=1, le=20)

    @model_validator(mode="after")
    def _validate_provider_credentials(self) -> "Settings":
        # Mock providers are only acceptable outside of production. They make
        # it too easy to ship a non-functional service to a real environment.
        if self.app_env == "production":
            if self.llm_provider == "mock":
                raise ValueError("LLM_PROVIDER='mock' is not allowed when APP_ENV='production'.")
            if self.embedding_provider == "mock":
                raise ValueError(
                    "EMBEDDING_PROVIDER='mock' is not allowed when APP_ENV='production'."
                )

        # Each non-mock provider needs its credentials wired up. Catching this
        # at startup is much friendlier than failing on the first request.
        required_keys: dict[str, str] = {
            "openai": self.openai_api_key,
            "anthropic": self.anthropic_api_key,
            "gemini": self.gemini_api_key,
            "xai": self.xai_api_key,
        }
        if self.llm_provider in required_keys and not required_keys[self.llm_provider]:
            raise ValueError(
                f"LLM_PROVIDER='{self.llm_provider}' requires the matching API key to be set."
            )

        embedding_keys: dict[str, str] = {
            "openai": self.openai_api_key,
            "gemini": self.gemini_api_key,
        }
        if (
            self.embedding_provider in embedding_keys
            and not embedding_keys[self.embedding_provider]
        ):
            raise ValueError(
                f"EMBEDDING_PROVIDER='{self.embedding_provider}' requires the matching API key."
            )

        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
