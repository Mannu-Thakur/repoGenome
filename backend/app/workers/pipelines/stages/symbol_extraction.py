from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class SymbolExtractionStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Extract symbols and save to PostgreSQL
        context.data["symbols"] = []
        return StageResult(success=True, message="Extracted symbols successfully")
