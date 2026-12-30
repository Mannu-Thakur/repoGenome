from pathlib import Path
import shutil
import tempfile
from typing import List, Optional
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.repository_service import RepositoryService
from app.core.config import settings
from app.core.dependencies import (
    User,
    ensure_project_access,
    ensure_repository_access,
    get_accessible_org_ids,
    require_auth_in_production,
)
from app.core.exceptions import ArchiveSecurityError
from app.infrastructure.postgres.session import get_db
from app.domain.models import Repository
from app.schemas.repository import RepositoryCreate, RepositoryResponse

router = APIRouter(prefix="/repositories", tags=["Repositories"])
_WRITE_ROLES = {"owner", "admin", "member"}
_DELETE_ROLES = {"owner", "admin"}


def get_repo_service(db: AsyncSession = Depends(get_db)) -> RepositoryService:
    return RepositoryService(db)


@router.post("", response_model=RepositoryResponse)
async def create_repository(
    repo_in: RepositoryCreate,
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> Repository:
    if repo_in.project_id is None and settings.app_env != "development":
        raise HTTPException(status_code=422, detail="Select an organization project first")
    if repo_in.project_id is not None:
        await ensure_project_access(db, repo_in.project_id, current_user, allowed_roles=_WRITE_ROLES)
    return await service.create_repository(repo_in)


@router.post("/upload", response_model=RepositoryResponse)
async def upload_repository_archive(
    file: UploadFile = File(...),
    name: Optional[str] = Form(default=None),
    branch: Optional[str] = Form(default=None),
    project_id: Optional[str] = Form(default=None),
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> Repository:
    parsed_project_id: Optional[uuid.UUID] = None
    if project_id and project_id.strip():
        try:
            parsed_project_id = uuid.UUID(project_id.strip())
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid project_id")
        await ensure_project_access(db, parsed_project_id, current_user, allowed_roles=_WRITE_ROLES)

    if parsed_project_id is None and settings.app_env != "development":
        raise HTTPException(status_code=422, detail="Select an organization project first")
    filename = file.filename or "upload.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Only .zip archives are supported")

    repo_name = (name or Path(filename).stem or "uploaded-repo").strip()
    if not 1 <= len(repo_name) <= 255:
        raise HTTPException(status_code=422, detail="Repository name must contain 1 to 255 characters")

    max_bytes = settings.security.max_upload_size_mb * 1024 * 1024
    temp_root = Path(tempfile.mkdtemp(prefix="repogenome_upload_"))
    archive_path = temp_root / "upload.zip"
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
        if total_written == 0:
            raise HTTPException(status_code=400, detail="Uploaded archive is empty")

        repo = await service.create_repository_from_archive(
            name=repo_name,
            archive_path=archive_path,
            extracted_dir=extracted_dir,
            branch=branch,
            project_id=parsed_project_id,
        )
        return repo
    except ArchiveSecurityError as exc:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail=exc.message)
    except HTTPException:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise
    except Exception:
        shutil.rmtree(extracted_dir, ignore_errors=True)
        raise HTTPException(status_code=400, detail="Failed to process uploaded archive")
    finally:
        shutil.rmtree(temp_root, ignore_errors=True)


@router.get("", response_model=List[RepositoryResponse])
async def list_repositories(
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> list[Repository]:
    allowed_org_ids: set[uuid.UUID] | None = None
    if current_user is None:
        allowed_org_ids = set()
    elif not current_user.is_superuser:
        allowed_org_ids = await get_accessible_org_ids(db, current_user)
    return await service.list_repositories(allowed_org_ids=allowed_org_ids)


@router.get("/{id}", response_model=RepositoryResponse)
async def get_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> Repository:
    await ensure_repository_access(db, id, current_user)
    repo = await service.get_repository(id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    repo.stats = await service.get_repository_metrics(id)
    return repo


@router.delete("/{id}")
async def delete_repository(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, str]:
    await ensure_repository_access(db, id, current_user, allowed_roles=_DELETE_ROLES)
    success = await service.soft_delete_repository(id)
    if not success:
        raise HTTPException(status_code=404, detail="Repository not found")
    return {"status": "deleted"}


@router.get("/{id}/metrics")
async def get_repository_metrics(
    id: uuid.UUID,
    service: RepositoryService = Depends(get_repo_service),
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    await ensure_repository_access(db, id, current_user)
    repo = await service.get_repository(id)
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return await service.get_repository_metrics(id)
