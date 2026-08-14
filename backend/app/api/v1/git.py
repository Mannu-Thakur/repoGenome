import uuid
from fastapi import APIRouter, Depends
from app.application.services.git_service import GitService

router = APIRouter(prefix="/repositories/{repository_id}/git", tags=["Git"])

def get_git_service() -> GitService:
    return GitService()

@router.get("/commits")
async def get_commits(
    repository_id: uuid.UUID,
    service: GitService = Depends(get_git_service)
):
    return await service.list_commits(repository_id)

@router.get("/hotspots")
async def get_hotspots(
    repository_id: uuid.UUID,
    service: GitService = Depends(get_git_service)
):
    return await service.get_hotspots(repository_id)
