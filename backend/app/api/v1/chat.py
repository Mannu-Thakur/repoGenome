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

SESSION_REPO_MAP: dict[uuid.UUID, uuid.UUID] = {}

async def _save_session(session_id: uuid.UUID, repository_id: uuid.UUID):
    SESSION_REPO_MAP[session_id] = repository_id
    try:
        from app.infrastructure.redis.client import get_redis_client
        client = get_redis_client()
        await client.set(f"chat_session:{session_id}", str(repository_id), ex=86400)
    except Exception:
        pass

async def _get_session_repo(session_id: uuid.UUID) -> uuid.UUID | None:
    if session_id in SESSION_REPO_MAP:
        return SESSION_REPO_MAP[session_id]
    try:
        from app.infrastructure.redis.client import get_redis_client
        client = get_redis_client()
        val = await client.get(f"chat_session:{session_id}")
        if val:
            repo_uuid = uuid.UUID(val)
            SESSION_REPO_MAP[session_id] = repo_uuid
            return repo_uuid
    except Exception:
        pass
    return None

@router.post("/repositories/{repository_id}/chat/sessions", response_model=ChatSessionResponse)
async def create_chat_session(repository_id: uuid.UUID) -> ChatSessionResponse:
    if len(SESSION_REPO_MAP) > 1000:
        oldest_keys = list(SESSION_REPO_MAP.keys())[:200]
        for k in oldest_keys:
            SESSION_REPO_MAP.pop(k, None)

    session_id = uuid.uuid4()
    await _save_session(session_id, repository_id)
    return ChatSessionResponse(session_id=session_id, repository_id=repository_id)

@router.post("/chat/sessions/{session_id}/messages", response_model=FinalResponse)
async def send_chat_message(
    session_id: uuid.UUID,
    request: ChatMessageRequest,
    ai_service: AIService = Depends(get_ai_service)
) -> FinalResponse:
    try:
        saved_repo = await _get_session_repo(session_id)
        repo_id = request.repository_id or saved_repo or uuid.uuid4()
        response = await ai_service.process_query(request.message, repo_id)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
