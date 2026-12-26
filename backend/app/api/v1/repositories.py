from pathlib import Path
import shutil
import tempfile
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.repository_service import RepositoryService
from app.core.config import settings
from app.core.exceptions import ArchiveSecurityError
from app.infrastructure.postgres.session import get_db
from app.schemas.repository import RepositoryCreate, RepositoryResponse

router = APIRouter(prefix="/repositories", tags=["Repositories"])


def get_repo_service(db: AsyncSession = Depends(get_db)) -> RepositoryService:
    return RepositoryService(db)


@router.post("", response_model=RepositoryResponse)
async def create_repository(
    repo_in: RepositoryCreate,
    service: RepositoryService = Depends(get_repo_service),
):
    return await service.create_repository(repo_in)


@router.post("/upload", response_model=RepositoryResponse)
async def upload_repository_archive(
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    branch: Optional[str] = Form(default=None),
    service: RepositoryService = Depends(get_repo_service),
):
    filename = file.filename or "upload.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are supported")

    max_bytes = settings.security.max_upload_size_mb * 1024 * 1024
    temp_root = Path(tempfile.mkdtemp(prefix="repogenome_upload_"))
    archive_path = temp_root / Path(filename).name
    extracted_dir = Path(tempfile.mkdtemp(prefix="repogenome_extract_"))
    total_written = 0

    try:
        with archive_path.open("wb") as out:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break
                total_written += len(chunk)
                if total_written > max_bytes:
                    raise HTTPException(status_code=413, detail="Uploaded archive exceeds maximum size limit")
                out.write(chunk)

        repo_name = (name or Path(filename).stem or "uploaded-repo").strip()
        repo = await service.create_repository_from_archive(
            name=repo_name,
            archive_path=archive_path,
            extracted_dir=extracted_dir,
            branch=branch,
        )
        return repo
    except ArchiveSecurityError as exc:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=exc.message)
    except HTTPException:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise
    except Exception as exc:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=f"Failed to process archive: {str(exc)}")
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


@router.get("", response_model=List[RepositoryResponse])
async def list_repositories(
    service: RepositoryService = Depends(get_repo_service),
):
    return await service.list_repositories()


@router.get("/{id}", response_model=RepositoryResponse)
async def get_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
):
    repo = await service.get_repository(id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    repo.stats = await service.get_repository_metrics(id)
    return repo


@router.delete("/{id}")
async def delete_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
):
    success = await service.soft_delete_repository(id)
    if not success:
        raise HTTPException(status_code=404, detail="Repository not found")
    return {"status": "deleted"}


@router.get("/{id}/metrics")
async def get_repository_metrics(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
):
    return await service.get_repository_metrics(id)
