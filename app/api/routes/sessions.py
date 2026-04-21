from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.core.dependencies import get_session_service
from app.schemas.session import ChatSession
from app.services.session import SessionService

router = APIRouter()
session_service_dependency = Depends(get_session_service)


@router.post("/sessions", response_model=ChatSession, status_code=status.HTTP_201_CREATED)
async def create_session(service: SessionService = session_service_dependency) -> ChatSession:
    return await service.create_session()


@router.get("/sessions/{session_id}", response_model=ChatSession)
async def get_session(
    session_id: str,
    service: SessionService = session_service_dependency,
) -> ChatSession:
    session = await service.get_session(session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return session


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_session(
    session_id: str,
    service: SessionService = session_service_dependency,
) -> Response:
    removed = await service.delete_session(session_id)
    if not removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return Response(status_code=status.HTTP_204_NO_CONTENT)

