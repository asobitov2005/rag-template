from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI

from app.api.errors import register_exception_handlers
from app.api.routes import chat, health, ingest, sessions
from app.core.config import get_settings
from app.core.dependencies import get_broker, get_session_service
from app.core.logging import configure_logging
from app.observability.langsmith import configure_langsmith

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    broker = get_broker()
    sessions_service = get_session_service()
    try:
        await broker.declare_topology()
        logger.info("api.startup.broker_ready")
    except Exception:
        # We don't want startup to crash if the broker isn't reachable yet —
        # readiness checks will surface the failure. Log loudly so it's visible.
        logger.exception("api.startup.broker_unreachable")
    try:
        await sessions_service.initialize()
        logger.info("api.startup.sessions_ready")
    except Exception:
        logger.exception("api.startup.sessions_unreachable")
    yield
    await sessions_service.close()
    await broker.close()
    logger.info("api.shutdown.complete")


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.log_level)
    configure_langsmith(settings)

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    register_exception_handlers(app)

    app.include_router(health.router, tags=["health"])
    app.include_router(chat.router, prefix="/v1", tags=["chat"])
    app.include_router(ingest.router, prefix="/v1", tags=["ingest"])
    app.include_router(sessions.router, prefix="/v1", tags=["sessions"])
    return app


app = create_app()
