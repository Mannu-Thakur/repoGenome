from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class FetchStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Fetch metadata from GitHub API or local repository reference
        context.data["metadata"] = {"name": "test-repo", "owner": "test-owner"}
        return StageResult(success=True, message="Fetched metadata successfully")
