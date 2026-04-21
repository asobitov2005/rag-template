import pytest

from app.core.config import Settings


def test_postgres_session_backend_requires_connection_url() -> None:
    with pytest.raises(ValueError, match="SESSION_BACKEND='postgres'"):
        Settings(session_backend="postgres", session_postgres_url="")


def test_production_requires_postgres_session_backend() -> None:
    with pytest.raises(ValueError, match="SESSION_BACKEND must be 'postgres'"):
        Settings(
            app_env="production",
            llm_provider="openai",
            openai_api_key="test-key",
            embedding_provider="openai",
            session_backend="memory",
        )


def test_production_allows_postgres_session_backend() -> None:
    settings = Settings(
        app_env="production",
        llm_provider="openai",
        openai_api_key="test-key",
        embedding_provider="openai",
        session_backend="postgres",
        session_postgres_url="postgresql://rag:rag@localhost:5432/rag",
    )
    assert settings.session_backend == "postgres"

