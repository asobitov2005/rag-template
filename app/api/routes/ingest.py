from fastapi import APIRouter, Depends, status

from app.core.dependencies import get_ingest_service
from app.schemas.ingest import IngestRequest, IngestResponse
from app.services.ingest import IngestService

router = APIRouter()
ingest_service_dependency = Depends(get_ingest_service)


@router.post("/ingest", response_model=IngestResponse, status_code=status.HTTP_202_ACCEPTED)
async def enqueue_ingest(
    payload: IngestRequest,
    service: IngestService = ingest_service_dependency,
) -> IngestResponse:
    return await service.enqueue(payload)
