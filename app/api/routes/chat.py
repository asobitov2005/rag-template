from fastapi import APIRouter, Depends

from app.core.dependencies import get_chat_service
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat import ChatService

router = APIRouter()
chat_service_dependency = Depends(get_chat_service)


@router.post("/chat", response_model=ChatResponse)
async def chat_completion(
    payload: ChatRequest,
    service: ChatService = chat_service_dependency,
) -> ChatResponse:
    return await service.run(payload)
