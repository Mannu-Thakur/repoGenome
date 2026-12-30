from typing import Optional
import uuid
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.application.services.git_service import GitService
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db

router = APIRouter(prefix="/repositories/{repository_id}/git", tags=["Git"])


def get_git_service(db: AsyncSession = Depends(get_db)) -> GitService:
    return GitService(session=db)


@router.get("/commits")
async def get_commits(
    repository_id: uuid.UUID,
    max_count: int = Query(default=30, ge=1, le=200),
    service: GitService = Depends(get_git_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.list_commits(repository_id, max_count=max_count)


@router.get("/hotspots")
async def get_hotspots(
    repository_id: uuid.UUID,
    days: int = Query(default=90, ge=1, le=365),
    service: GitService = Depends(get_git_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_hotspots(repository_id, days=days)
