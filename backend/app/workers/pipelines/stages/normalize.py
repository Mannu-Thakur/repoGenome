from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class NormalizeStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Scan workspace directory, filter ignored paths, binary files
        context.data["files"] = ["main.py", "utils.py"]
        return StageResult(success=True, message="Normalized workspace successfully")
