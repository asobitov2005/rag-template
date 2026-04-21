from functools import lru_cache

from app.core.config import get_settings
from app.graph.builder import build_chat_graph
from app.messaging.broker import RabbitBroker
from app.providers.factory import build_provider
from app.retrieval.service import RetrievalService
from app.services.chat import ChatService
from app.services.ingest import IngestService
from app.services.session import SessionService


@lru_cache(maxsize=1)
def get_broker() -> RabbitBroker:
    return RabbitBroker(get_settings())


@lru_cache(maxsize=1)
def get_retrieval_service() -> RetrievalService:
    return RetrievalService(get_settings())


@lru_cache(maxsize=1)
def get_session_service() -> SessionService:
    settings = get_settings()
    return SessionService(
        ttl_minutes=settings.session_ttl_minutes,
        max_messages=settings.session_max_messages,
        backend=settings.session_backend,
        postgres_url=settings.session_postgres_url,
        postgres_min_pool_size=settings.session_pg_min_pool_size,
        postgres_max_pool_size=settings.session_pg_max_pool_size,
        cleanup_interval_seconds=settings.session_cleanup_interval_seconds,
    )


@lru_cache(maxsize=1)
def get_chat_service() -> ChatService:
    provider = build_provider(get_settings())
    retrieval = get_retrieval_service()
    sessions = get_session_service()
    graph = build_chat_graph(provider=provider, retrieval=retrieval)
    return ChatService(provider=provider, retrieval=retrieval, graph=graph, sessions=sessions)


@lru_cache(maxsize=1)
def get_ingest_service() -> IngestService:
    return IngestService(settings=get_settings(), broker=get_broker())
