from typing import Optional
import uuid
import structlog
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.ai_service import AIService, FinalResponse, get_ai_service
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/repositories/{repository_id}/query", tags=["queries"])


class QueryRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    query: str = Field(min_length=1, max_length=4000)


@router.post("", response_model=FinalResponse)
async def execute_query(
    repository_id: uuid.UUID,
    request: QueryRequest,
    ai_service: AIService = Depends(get_ai_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> FinalResponse:
    await ensure_repository_access(db, repository_id, current_user)
    clean_query = request.query.strip()
    if not clean_query:
        raise HTTPException(status_code=422, detail="Query cannot be empty")
    try:
        response = await ai_service.process_query(
            clean_query,
            repository_id,
            user_id=current_user.id if current_user is not None else None,
        )
        if current_user is not None:
            await db.commit()
        return response
    except HTTPException:
        raise
    except Exception:
        await db.rollback()
        logger.exception("Failed executing AI query", repository_id=str(repository_id))
        raise HTTPException(status_code=500, detail="Failed to execute query")
