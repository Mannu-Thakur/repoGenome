import uuid
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
import structlog
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.ai_service import AIService, FinalResponse, get_ai_service
from app.core.dependencies import User, require_auth_in_production
from app.domain.models import ChatMessage, ChatSession
from app.infrastructure.postgres.session import get_db

logger = structlog.get_logger(__name__)
router = APIRouter(tags=["chat"])


class ChatMessageRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    message: str = Field(min_length=1, max_length=4000)
    repository_id: uuid.UUID | None = None


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(frozen=True)
    session_id: uuid.UUID
    repository_id: uuid.UUID
    title: str | None = None


class ChatHistoryMessage(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: uuid.UUID
    role: str
    content: str
    created_at: str | None = None


# In-process fallback map — only used when Redis/DB session persistence is unavailable.
SESSION_REPO_MAP: dict[uuid.UUID, uuid.UUID] = {}
SESSION_META_PREFIX = "repogenome_repo_id:"


def _encode_session_title(repository_id: uuid.UUID, title: str | None = None) -> str:
    clean = (title or "Architecture Chat").strip()[:180]
    return f"{SESSION_META_PREFIX}{repository_id}|{clean}"


def _decode_session_title(raw_title: str) -> tuple[uuid.UUID | None, str]:
    if raw_title and raw_title.startswith(SESSION_META_PREFIX):
        rest = raw_title[len(SESSION_META_PREFIX) :]
        repo_part, _, label = rest.partition("|")
        try:
            return uuid.UUID(repo_part), (label or "Architecture Chat")
        except ValueError:
            return None, (label or "Architecture Chat")
    return None, (raw_title or "Architecture Chat")


async def _save_session_cache(session_id: uuid.UUID, repository_id: uuid.UUID) -> None:
    try:
        from app.infrastructure.redis.client import get_redis_client

        client = get_redis_client()
        await client.set(f"chat_session:{session_id}", str(repository_id), ex=86400)
    except Exception:
        pass
    SESSION_REPO_MAP[session_id] = repository_id


async def _get_session_repo(session_id: uuid.UUID, db: AsyncSession) -> uuid.UUID | None:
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

    if session_id in SESSION_REPO_MAP:
        return SESSION_REPO_MAP[session_id]

    try:
        row = (
            await db.execute(select(ChatSession).where(ChatSession.id == session_id))
        ).scalars().first()
        if row:
            parsed_repo_id, _ = _decode_session_title(row.title)
            if parsed_repo_id:
                SESSION_REPO_MAP[session_id] = parsed_repo_id
                return parsed_repo_id
    except Exception:
        pass
    return None


@router.post("/repositories/{repository_id}/chat/sessions", response_model=ChatSessionResponse)
async def create_chat_session(
    repository_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> ChatSessionResponse:
    if len(SESSION_REPO_MAP) > 1000:
        for k in list(SESSION_REPO_MAP.keys())[:200]:
            SESSION_REPO_MAP.pop(k, None)

    session_id = uuid.uuid4()
    if current_user is not None:
        chat_session = ChatSession(
            id=session_id,
            user_id=current_user.id,
            title=_encode_session_title(repository_id, "Architecture Chat"),
        )
        db.add(chat_session)
        await db.commit()

    await _save_session_cache(session_id, repository_id)
    return ChatSessionResponse(
        session_id=session_id,
        repository_id=repository_id,
        title="Architecture Chat",
    )


@router.get("/repositories/{repository_id}/chat/sessions", response_model=List[ChatSessionResponse])
async def list_chat_sessions(
    repository_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> List[ChatSessionResponse]:
    if current_user is None:
        return [
            ChatSessionResponse(session_id=sid, repository_id=rid, title="Architecture Chat")
            for sid, rid in list(SESSION_REPO_MAP.items())[:limit]
            if rid == repository_id
        ]

    rows = (
        await db.execute(
            select(ChatSession)
            .where(ChatSession.user_id == current_user.id)
            .order_by(ChatSession.created_at.desc())
            .limit(limit * 3)
        )
    ).scalars().all()
    results: List[ChatSessionResponse] = []
    for row in rows:
        parsed_repo_id, label = _decode_session_title(row.title)
        if parsed_repo_id == repository_id:
            results.append(
                ChatSessionResponse(session_id=row.id, repository_id=repository_id, title=label)
            )
            if len(results) >= limit:
                break
    return results


@router.get("/chat/sessions/{session_id}/messages", response_model=List[ChatHistoryMessage])
async def get_chat_messages(
    session_id: uuid.UUID,
    limit: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> List[ChatHistoryMessage]:
    chat_session = (
        await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    ).scalars().first()
    if chat_session is None:
        if session_id in SESSION_REPO_MAP:
            return []
        raise HTTPException(status_code=404, detail="Chat session not found")
    if current_user is not None and chat_session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to chat session")

    rows = (
        await db.execute(
            select(ChatMessage)
            .where(ChatMessage.session_id == session_id)
            .order_by(ChatMessage.created_at.asc())
            .limit(limit)
        )
    ).scalars().all()
    return [
        ChatHistoryMessage(
            id=row.id,
            role=row.role,
            content=row.content,
            created_at=row.created_at.isoformat() if row.created_at else None,
        )
        for row in rows
    ]


@router.post("/chat/sessions/{session_id}/messages", response_model=FinalResponse)
async def send_chat_message(
    session_id: uuid.UUID,
    request: ChatMessageRequest,
    ai_service: AIService = Depends(get_ai_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> FinalResponse:
    chat_session = (
        await db.execute(select(ChatSession).where(ChatSession.id == session_id))
    ).scalars().first()
    if chat_session is not None and current_user is not None and chat_session.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied to chat session")

    saved_repo = await _get_session_repo(session_id, db)
    if saved_repo is not None and request.repository_id is not None and request.repository_id != saved_repo:
        raise HTTPException(status_code=400, detail="Chat session is bound to a different repository")
    repo_id = saved_repo or request.repository_id
    if repo_id is None:
        raise HTTPException(status_code=404, detail="Chat session not found or missing repository_id")

    try:
        response = await ai_service.process_query(
            request.message,
            repo_id,
            user_id=current_user.id if current_user is not None else None,
        )
        if chat_session is not None:
            db.add(
                ChatMessage(
                    id=uuid.uuid4(),
                    session_id=session_id,
                    role="user",
                    content=request.message,
                )
            )
            db.add(
                ChatMessage(
                    id=uuid.uuid4(),
                    session_id=session_id,
                    role="assistant",
                    content=response.answer,
                )
            )
            await db.commit()
        elif current_user is not None:
            await db.commit()
        return response
    except HTTPException:
        raise
    except Exception:
        await db.rollback()
        logger.exception("Failed processing chat message", session_id=str(session_id))
        raise HTTPException(status_code=500, detail="Failed to process chat message")
