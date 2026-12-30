from typing import Optional
import uuid
import structlog
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.index_service import serialize_index_job
from app.core.dependencies import User, ensure_repository_access, require_auth_in_production
from app.core.exceptions import RepoGenomeError
from app.domain.enums import JobStatus
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.infrastructure.postgres.session import get_db
from app.workers.pipelines.state_machine import JobStateMachine

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/jobs", tags=["Jobs"])
_WRITE_ROLES = {"owner", "admin", "member"}


@router.get("/{job_id}")
async def get_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    repo = IndexJobRepository(db)
    job = await repo.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    await ensure_repository_access(db, job.repository_id, current_user)
    return serialize_index_job(job)


@router.post("/{job_id}/cancel")
async def cancel_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(require_auth_in_production),
) -> dict[str, object]:
    repo = IndexJobRepository(db)
    existing = await repo.get(job_id)
    if not existing:
        raise HTTPException(status_code=404, detail="Job not found")
    await ensure_repository_access(db, existing.repository_id, current_user, allowed_roles=_WRITE_ROLES)
    try:
        updated_job = await repo.transition_status(job_id, JobStatus.CANCELLED)
        await db.commit()

        if getattr(updated_job, "celery_task_id", None):
            try:
                from app.workers.worker import celery_app
                celery_app.control.revoke(updated_job.celery_task_id, terminate=True)
            except Exception as revoke_err:
                logger.warning("Failed revoking Celery task on cancel", job_id=str(job_id), error=str(revoke_err))

        try:
            await JobStateMachine().transition(
                str(job_id),
                "CANCELLED",
                progress=int(updated_job.progress or 0),
                message="Job cancelled by user",
                db_session=db,
                repository_id=str(updated_job.repository_id) if updated_job.repository_id else None,
            )
        except Exception as ws_err:
            logger.debug("Failed broadcasting job cancellation", job_id=str(job_id), error=str(ws_err))

        return serialize_index_job(updated_job)
    except RepoGenomeError as exc:
        await db.rollback()
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    except Exception:
        await db.rollback()
        logger.exception("Failed to cancel job", job_id=str(job_id))
        raise HTTPException(status_code=500, detail="Failed to cancel job")
