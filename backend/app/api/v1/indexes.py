import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.index_service import IndexService, serialize_index_job
from app.core.exceptions import RepoGenomeError
from app.infrastructure.postgres.session import get_db

router = APIRouter(prefix="/repositories/{repository_id}/indexes", tags=["Indexes"])


def get_index_service(db: AsyncSession = Depends(get_db)) -> IndexService:
    return IndexService(db)


@router.post("")
async def create_index(
    repository_id: uuid.UUID,
    service: IndexService = Depends(get_index_service),
):
    try:
        job = await service.submit_index_job(repository_id)
        return serialize_index_job(job)
    except RepoGenomeError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("")
async def list_indexes(
    repository_id: uuid.UUID,
    limit: int = Query(default=50, ge=1, le=100),
    service: IndexService = Depends(get_index_service),
):
    try:
        jobs = await service.list_indexes(repository_id, limit=limit)
        return [serialize_index_job(j) for j in jobs]
    except RepoGenomeError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
