import uuid
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.infrastructure.postgres.session import get_db
from app.application.services.risk_service import RiskService

router = APIRouter(prefix="/repositories/{repository_id}/risks", tags=["Risks"])


def get_risk_service(db: AsyncSession = Depends(get_db)) -> RiskService:
    return RiskService(session=db)


@router.get("")
async def get_risks(
    repository_id: uuid.UUID,
    severity: Optional[str] = Query(default=None),
    finding_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    service: RiskService = Depends(get_risk_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[dict[str, object]]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_risks(
        repository_id,
        severity=severity,
        finding_type=finding_type,
        limit=limit,
        offset=offset,
    )


@router.get("/summary")
async def get_risk_summary(
    repository_id: uuid.UUID,
    service: RiskService = Depends(get_risk_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, repository_id, current_user)
    return await service.get_risk_summary(repository_id)
