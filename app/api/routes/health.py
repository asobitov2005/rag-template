from fastapi import APIRouter, Response, status

from app.core.dependencies import get_broker, get_retrieval_service

router = APIRouter()


@router.get("/health/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
async def ready(response: Response) -> dict[str, object]:
    checks: dict[str, str] = {}
    overall_ok = True

    # Qdrant
    try:
        store = get_retrieval_service().store
        await store.client.get_collections()
        checks["qdrant"] = "ok"
    except Exception as exc:
        checks["qdrant"] = f"error: {exc.__class__.__name__}"
        overall_ok = False

    # RabbitMQ
    try:
        broker = get_broker()
        connection = await broker.connect()
        if connection.is_closed:
            raise ConnectionError("connection is closed")
        checks["rabbitmq"] = "ok"
    except Exception as exc:
        checks["rabbitmq"] = f"error: {exc.__class__.__name__}"
        overall_ok = False

    if not overall_ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {"status": "ok" if overall_ok else "degraded", "checks": checks}
