import uuid
from typing import Dict, Any
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.session import get_db
from app.application.services.impact_service import ImpactService

router = APIRouter(prefix="/repositories/{repository_id}/impact-analysis", tags=["Impact"])

def get_impact_service(db: AsyncSession = Depends(get_db)) -> ImpactService:
    return ImpactService(session=db)

@router.post("")
async def analyze_impact(
    repository_id: uuid.UUID,
    changes: Dict[str, Any],
    service: ImpactService = Depends(get_impact_service)
):
    return await service.calculate_impact(repository_id, changes)
