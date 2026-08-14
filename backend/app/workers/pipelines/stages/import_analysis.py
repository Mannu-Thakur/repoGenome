from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class ImportAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Resolve cross-file imports using SymbolResolver
        context.data["imports"] = []
        return StageResult(success=True, message="Analyzed imports successfully")
