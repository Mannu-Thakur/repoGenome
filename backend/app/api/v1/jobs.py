import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.index_service import serialize_index_job
from app.core.exceptions import RepoGenomeError
from app.domain.enums import JobStatus
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.infrastructure.postgres.session import get_db

router = APIRouter(prefix="/jobs", tags=["Jobs"])


@router.get("/{job_id}")
async def get_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    repo = IndexJobRepository(db)
    job = await repo.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return serialize_index_job(job)


@router.post("/{job_id}/cancel")
async def cancel_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    repo = IndexJobRepository(db)
    try:
        updated_job = await repo.transition_status(job_id, JobStatus.CANCELLED)
        await db.commit()
        return serialize_index_job(updated_job)
    except RepoGenomeError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to cancel job: {str(e)}")
