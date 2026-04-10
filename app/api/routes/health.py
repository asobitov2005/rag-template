from fastapi import APIRouter

from app.core.config import get_settings

router = APIRouter()


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "provider": settings.llm_provider,
        "vector_backend": "qdrant",
        "broker": "rabbitmq",
    }
