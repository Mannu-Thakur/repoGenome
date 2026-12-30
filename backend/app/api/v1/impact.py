import uuid
from typing import Optional
from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db
from app.application.services.impact_service import ImpactService

router = APIRouter(prefix="/repositories/{repository_id}/impact-analysis", tags=["Impact"])


class ImpactRequest(BaseModel):
    model_config = ConfigDict(extra="allow")
    target: Optional[str] = Field(default=None, max_length=500)
    symbol: Optional[str] = Field(default=None, max_length=500)
    depth: int = Field(default=3, ge=1, le=6)


def get_impact_service(db: AsyncSession = Depends(get_db)) -> ImpactService:
    return ImpactService(session=db)


@router.post("")
async def analyze_impact(
    repository_id: uuid.UUID,
    changes: ImpactRequest,
    service: ImpactService = Depends(get_impact_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.calculate_impact(repository_id, changes.model_dump())
