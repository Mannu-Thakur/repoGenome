import uuid
from sqlalchemy import select
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class FetchStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        metadata = dict(context.data.get("metadata") or {})

        # Resolve repository + source metadata from DB when job_id or repository_id is provided
        repo_id = context.data.get("repository_id")
        session = context.data.get("db_session")
        if session is not None and (repo_id or context.job_id):
            from app.domain.models import IndexJob, Repository, RepositoryBranch, RepositorySource

            if not repo_id:
                try:
                    job_uuid = uuid.UUID(str(context.job_id))
                    job = (await session.execute(select(IndexJob).where(IndexJob.id == job_uuid))).scalars().first()
                    if job:
                        repo_id = job.repository_id
                        context.data["repository_id"] = str(repo_id)
                except (ValueError, TypeError):
                    pass

            if repo_id:
                repo_uuid = uuid.UUID(str(repo_id)) if not isinstance(repo_id, uuid.UUID) else repo_id
                repo = (await session.execute(select(Repository).where(Repository.id == repo_uuid))).scalars().first()
                if repo:
                    metadata["name"] = repo.name
                    metadata["repository_id"] = str(repo.id)
                src = (
                    await session.execute(
                        select(RepositorySource)
                        .where(RepositorySource.repository_id == repo_uuid)
                        .order_by(RepositorySource.created_at.desc())
                    )
                ).scalars().first()
                if src:
                    if not context.data.get("branch") and not metadata.get("branch"):
                        metadata["branch"] = await session.scalar(
                            select(RepositoryBranch.name).where(
                                RepositoryBranch.source_id == src.id,
                                RepositoryBranch.is_default.is_(True),
                            )
                        )
                    metadata["source_url"] = src.source_url
                    metadata["source_type"] = src.source_type.value if hasattr(src.source_type, "value") else str(src.source_type)

        context.data["metadata"] = metadata
        return StageResult(success=True, message=f"Fetched metadata for {metadata.get('name', 'workspace')}")
