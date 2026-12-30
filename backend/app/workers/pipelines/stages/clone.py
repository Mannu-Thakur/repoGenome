import os
import uuid
from app.infrastructure.git.clone_manager import clone_manager
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class CloneStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Respect pre-populated local workspace directory
        if context.workspace_path and os.path.isdir(context.workspace_path):
            return StageResult(success=True, message=f"Using local workspace {context.workspace_path}")

        metadata = context.data.get("metadata") or {}
        source_url = context.data.get("source_url") or metadata.get("source_url")
        branch = context.data.get("branch") or metadata.get("branch") or "HEAD"

        if not source_url:
            return StageResult(success=False, message="No workspace_path or source_url provided")

        if source_url.startswith("https://"):
            cloned_path = await clone_manager.shallow_clone(source_url, branch=branch)
            context.workspace_path = str(cloned_path)
            context.data["cloned_path"] = cloned_path
            context.data["cleanup_workspace"] = True
            sha = await clone_manager.head_sha(cloned_path)
            expected = (context.data.get("webhook_payload") or {}).get("after")
            if expected and expected.lower() != sha:
                return StageResult(success=False, message="Branch moved since the webhook event")
            session = context.data.get("db_session")
            if session is not None and context.repository_version_id:
                from app.domain.models import IndexJob, RepositoryVersion

                job = await session.get(IndexJob, uuid.UUID(str(context.job_id)))
                version = await session.get(
                    RepositoryVersion, uuid.UUID(str(context.repository_version_id))
                )
                if not job or not version:
                    return StageResult(success=False, message="Missing job or version")
                job.commit_sha = version.commit_sha = sha
                await session.flush()
            context.data["commit_sha"] = sha
            return StageResult(success=True, message="Cloned repository")

        return StageResult(success=False, message="Unsupported or missing repository source")
