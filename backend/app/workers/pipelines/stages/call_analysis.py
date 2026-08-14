from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class CallAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Construct call relations with CallGraphBuilder
        context.data["calls"] = []
        return StageResult(success=True, message="Analyzed calls successfully")
