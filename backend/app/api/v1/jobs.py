import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.session import get_db
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.domain.enums import JobStatus

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.get("/{job_id}")
async def get_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    repo = IndexJobRepository(db)
    job = await repo.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {
        "job_id": str(job.id),
        "status": job.status.value if hasattr(job.status, 'value') else str(job.status),
        "progress": job.progress,
        "current_stage": job.current_stage,
        "files_processed": job.files_processed,
        "symbols_extracted": job.symbols_extracted
    }

@router.post("/{job_id}/cancel")
async def cancel_job(job_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    repo = IndexJobRepository(db)
    try:
        updated_job = await repo.transition_status(job_id, JobStatus.CANCELLED)
        await db.commit()
        return {
            "job_id": str(updated_job.id),
            "status": updated_job.status.value if hasattr(updated_job.status, 'value') else str(updated_job.status)
        }
    except Exception as e:
        await db.rollback()
        from app.core.exceptions import RepoGenomeError
        if isinstance(e, RepoGenomeError):
            raise HTTPException(status_code=e.status_code, detail=e.message)
        raise HTTPException(status_code=500, detail=f"Failed to cancel job: {str(e)}")
