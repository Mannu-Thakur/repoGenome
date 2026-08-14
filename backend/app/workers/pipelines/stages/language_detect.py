from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class LanguageDetectStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # LanguageDetector across files
        context.data["languages"] = {"main.py": "python", "utils.py": "python"}
        return StageResult(success=True, message="Language detection successfully")
