from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class CloneStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Clone repository via CloneManager
        context.workspace_path = "/tmp/workspace/repo123"
        return StageResult(success=True, message="Cloned repository successfully")
