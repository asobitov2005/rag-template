from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "rag-microservice"
    app_env: Literal["local", "staging", "production"] = "local"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"

    llm_provider: str = "mock"
    llm_model: str = "gpt-5-mini"
    llm_base_url: str = ""
    embedding_provider: str = "openai"
    embedding_model: str = "text-embedding-3-small"

    openai_api_key: str = ""
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    xai_api_key: str = ""

    langsmith_api_key: str = ""
    langsmith_tracing: bool = False
    langsmith_project: str = "rag-microservice"

    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "rag"
    postgres_user: str = "rag"
    postgres_password: str = "rag"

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


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
