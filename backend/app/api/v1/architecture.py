import uuid
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.architecture_service import ArchitectureService
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db

router = APIRouter(prefix="/repositories/{repository_id}/architecture", tags=["Architecture"])


class LayerCheckRequest(BaseModel):
    model_config = ConfigDict(frozen=True)
    layer_config: Optional[Dict[str, List[str]]] = None


def get_architecture_service(db: AsyncSession = Depends(get_db)) -> ArchitectureService:
    return ArchitectureService(session=db)


@router.get("/metrics")
async def get_architecture_metrics(
    repository_id: uuid.UUID,
    top_n: int = Query(default=10, ge=1, le=50),
    service: ArchitectureService = Depends(get_architecture_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_metrics(repository_id, top_n=top_n)


@router.get("/smells")
async def get_architecture_smells(
    repository_id: uuid.UUID,
    service: ArchitectureService = Depends(get_architecture_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_smells(repository_id)


@router.post("/layer-check")
async def check_architecture_layers(
    repository_id: uuid.UUID,
    body: LayerCheckRequest | None = None,
    service: ArchitectureService = Depends(get_architecture_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.validate_layers(repository_id, layer_config=body.layer_config if body else None)
