import uuid
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.session import get_db
from app.application.services.dependency_service import DependencyService

router = APIRouter(prefix="/repositories/{repository_id}", tags=["Dependencies"])

def get_dep_service(db: AsyncSession = Depends(get_db)) -> DependencyService:
    return DependencyService(session=db)

@router.get("/dependencies")
async def get_dependencies(
    repository_id: uuid.UUID,
    service: DependencyService = Depends(get_dep_service)
):
    return await service.get_dependencies(repository_id)

@router.get("/cycles")
async def get_cycles(
    repository_id: uuid.UUID,
    service: DependencyService = Depends(get_dep_service)
):
    return await service.get_cycles(repository_id)
