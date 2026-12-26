import os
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

        if os.path.isdir(source_url):
            context.workspace_path = source_url
            return StageResult(success=True, message=f"Using local repository path {source_url}")

        if source_url.startswith(("http://", "https://", "git://", "git@")):
            cloned_path = await clone_manager.shallow_clone(source_url, branch=branch)
            context.workspace_path = str(cloned_path)
            context.data["cloned_path"] = cloned_path
            context.data["cleanup_workspace"] = True
            return StageResult(success=True, message=f"Cloned repository to {cloned_path}")

        return StageResult(success=False, message=f"Unsupported or missing repository source: {source_url}")
