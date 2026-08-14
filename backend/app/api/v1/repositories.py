from typing import List
import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.session import get_db
from app.application.services.repository_service import RepositoryService
from app.schemas.repository import RepositoryCreate, RepositoryResponse

router = APIRouter(prefix="/repositories", tags=["Repositories"])

def get_repo_service(db: AsyncSession = Depends(get_db)) -> RepositoryService:
    return RepositoryService(db)

@router.post("", response_model=RepositoryResponse)
async def create_repository(
    repo_in: RepositoryCreate,
    service: RepositoryService = Depends(get_repo_service)
):
    return await service.create_repository(repo_in)

@router.get("", response_model=List[RepositoryResponse])
async def list_repositories(
    service: RepositoryService = Depends(get_repo_service)
):
    return await service.list_repositories()

@router.get("/{id}", response_model=RepositoryResponse)
async def get_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service)
):
    repo = await service.get_repository(id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return repo

@router.delete("/{id}")
async def delete_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service)
):
    success = await service.soft_delete_repository(id)
    if not success:
        raise HTTPException(status_code=404, detail="Repository not found")
    return {"status": "deleted"}

@router.get("/{id}/metrics")
async def get_repository_metrics(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service)
):
    return await service.get_repository_metrics(id)
