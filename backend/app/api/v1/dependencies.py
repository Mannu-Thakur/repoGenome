from typing import Optional
import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db
from app.application.services.dependency_service import DependencyService

router = APIRouter(prefix="/repositories/{repository_id}", tags=["Dependencies"])

def get_dep_service(db: AsyncSession = Depends(get_db)) -> DependencyService:
    return DependencyService(session=db)

@router.get("/dependencies")
async def get_dependencies(
    repository_id: uuid.UUID,
    service: DependencyService = Depends(get_dep_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_dependencies(repository_id)

@router.get("/cycles")
async def get_cycles(
    repository_id: uuid.UUID,
    service: DependencyService = Depends(get_dep_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_cycles(repository_id)
