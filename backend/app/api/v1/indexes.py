import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.session import get_db
from app.application.services.index_service import IndexService

router = APIRouter(prefix="/repositories/{repository_id}/indexes", tags=["Indexes"])

def get_index_service(db: AsyncSession = Depends(get_db)) -> IndexService:
    return IndexService(db)

@router.post("")
async def create_index(
    repository_id: uuid.UUID,
    service: IndexService = Depends(get_index_service)
):
    job = await service.submit_index_job(repository_id)
    return {"job_id": str(job.id), "status": job.status}

@router.get("")
async def list_indexes(
    repository_id: uuid.UUID,
    service: IndexService = Depends(get_index_service)
):
    # Dummy response
    return []
