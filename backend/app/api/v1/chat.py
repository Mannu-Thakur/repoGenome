from fastapi import APIRouter, Depends, HTTPException
import uuid
from pydantic import BaseModel, ConfigDict
from app.application.services.ai_service import AIService, FinalResponse, get_ai_service

router = APIRouter(tags=["chat"])

class ChatMessageRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    message: str
    repository_id: uuid.UUID | None = None

class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    session_id: uuid.UUID
    repository_id: uuid.UUID

# In-memory session tracking for active chat sessions with size bounding
SESSION_REPO_MAP: dict[uuid.UUID, uuid.UUID] = {}

@router.post("/repositories/{repository_id}/chat/sessions", response_model=ChatSessionResponse)
async def create_chat_session(repository_id: uuid.UUID) -> ChatSessionResponse:
    if len(SESSION_REPO_MAP) > 500:
        # Evict oldest session keys
        oldest_keys = list(SESSION_REPO_MAP.keys())[:100]
        for k in oldest_keys:
            SESSION_REPO_MAP.pop(k, None)

    session_id = uuid.uuid4()
    SESSION_REPO_MAP[session_id] = repository_id
    return ChatSessionResponse(session_id=session_id, repository_id=repository_id)

@router.post("/chat/sessions/{session_id}/messages", response_model=FinalResponse)
async def send_chat_message(
    session_id: uuid.UUID,
    request: ChatMessageRequest,
    ai_service: AIService = Depends(get_ai_service)
) -> FinalResponse:
    try:
        repo_id = request.repository_id or SESSION_REPO_MAP.get(session_id) or uuid.uuid4()
        response = await ai_service.process_query(request.message, repo_id)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
