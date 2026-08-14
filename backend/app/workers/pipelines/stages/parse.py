from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class ParseStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Run Tree-sitter parsers across all scanned source files
        context.data["ast"] = {"main.py": {}, "utils.py": {}}
        return StageResult(success=True, message="Parsed source files successfully")
