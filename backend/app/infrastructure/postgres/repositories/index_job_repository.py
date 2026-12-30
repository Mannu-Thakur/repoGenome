from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy import and_, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import IndexJob
from app.domain.enums import JobStatus, JobType
from app.core.exceptions import ConflictError

class IndexJobRepository(BaseRepository[IndexJob]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, IndexJob)
    
    async def create_job(
        self,
        repository_id: UUID,
        job_type: JobType,
        trigger: str,
        commit_sha: str,
        base_commit_sha: str | None = None
    ) -> IndexJob:
        return await super().create(
            repository_id=repository_id,
            job_type=job_type,
            trigger=trigger,
            commit_sha=commit_sha,
            base_commit_sha=base_commit_sha,
            status=JobStatus.QUEUED
        )
    
    async def get_active_job(self, repository_id: UUID) -> IndexJob | None:
        active_statuses = [
            JobStatus.QUEUED, JobStatus.CLONING, JobStatus.PARSING, JobStatus.ANALYZING,
            JobStatus.BUILDING_GRAPH, JobStatus.ANALYZING_RISKS, JobStatus.BUILDING_INDEX
        ]
        result = await self.session.execute(
            select(IndexJob)
            .where(IndexJob.repository_id == repository_id)
            .where(IndexJob.status.in_(active_statuses))
            .order_by(IndexJob.created_at.desc(), IndexJob.id.desc())
        )
        return result.scalars().first()

    async def transition_status(self, job_id: UUID, new_status: JobStatus) -> IndexJob:
        job = await self.get_by_id_or_raise(job_id)
        from app.domain.enums.job_status import VALID_TRANSITIONS

        allowed = VALID_TRANSITIONS.get(job.status, set())
        if new_status not in allowed and new_status != job.status:
            raise ConflictError(f"Cannot transition job from {job.status} to {new_status}")

        values_to_update: dict[str, JobStatus | datetime] = {"status": new_status}
        if new_status in [JobStatus.CLONING, JobStatus.PARSING, JobStatus.ANALYZING] and job.started_at is None:
            values_to_update["started_at"] = datetime.now(timezone.utc)
        elif new_status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
            values_to_update["completed_at"] = datetime.now(timezone.utc)

        res = await self.session.execute(
            update(IndexJob)
            .where(IndexJob.id == job_id, IndexJob.status == job.status)
            .values(**values_to_update)
        )
        if (res.rowcount or 0) == 0:
            raise ConflictError(f"Concurrent status change prevented transition of job {job_id} to {new_status}")
        return await self.get_by_id_or_raise(job_id)

    async def update_progress(self, job_id: UUID, progress: int, current_stage: str, files_processed: int) -> None:
        await self.session.execute(
            update(IndexJob)
            .where(IndexJob.id == job_id)
            .values(
                progress=progress,
                current_stage=current_stage,
                files_processed=files_processed,
                updated_at=datetime.now(timezone.utc)
            )
        )

    async def complete_job(self, job_id: UUID, symbols_extracted: int, nodes_created: int, edges_created: int) -> None:
        await self.session.execute(
            update(IndexJob)
            .where(
                IndexJob.id == job_id,
                IndexJob.status.not_in([JobStatus.CANCELLED, JobStatus.FAILED]),
            )
            .values(
                status=JobStatus.COMPLETED,
                progress=100,
                current_stage="completed",
                completed_at=datetime.now(timezone.utc),
                symbols_extracted=symbols_extracted,
                graph_nodes_created=nodes_created,
                graph_edges_created=edges_created
            )
        )

    async def fail_job(self, job_id: UUID, error_code: str, error_message: str) -> None:
        await self.session.execute(
            update(IndexJob)
            .where(
                IndexJob.id == job_id,
                IndexJob.status.not_in([JobStatus.CANCELLED, JobStatus.COMPLETED]),
            )
            .values(
                status=JobStatus.FAILED,
                completed_at=datetime.now(timezone.utc),
                error_code=error_code,
                error_message=error_message
            )
        )

    async def get_jobs_by_repository(self, repository_id: UUID, limit: int, cursor: UUID | None) -> list[IndexJob]:
        query = (
            select(IndexJob)
            .where(IndexJob.repository_id == repository_id)
            .order_by(IndexJob.created_at.desc(), IndexJob.id.desc())
        )

        if cursor is not None:
            cursor_row = (
                await self.session.execute(
                    select(IndexJob.created_at, IndexJob.id)
                    .where(IndexJob.id == cursor, IndexJob.repository_id == repository_id)
                )
            ).first()
            if cursor_row is None:
                return []
            cursor_created_at, cursor_id = cursor_row
            query = query.where(
                or_(
                    IndexJob.created_at < cursor_created_at,
                    and_(IndexJob.created_at == cursor_created_at, IndexJob.id < cursor_id),
                )
            )

        query = query.limit(max(1, min(int(limit), 200)))
        result = await self.session.execute(query)
        return list(result.scalars().all())
