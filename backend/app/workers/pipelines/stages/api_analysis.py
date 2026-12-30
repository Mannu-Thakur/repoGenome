from app.analysis.parser.language_detector import LanguageDetector
from app.analysis.api_analysis.detector import FrameworkDetector
from app.analysis.api_analysis.extractors.fastapi_extractor import FastAPIExtractor
from app.analysis.api_analysis.extractors.express_extractor import ExpressExtractor
from app.analysis.api_analysis.extractors.spring_extractor import SpringExtractor
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class ApiAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        workspace = context.workspace_path

        frameworks: list[str] = []
        if workspace:
            frameworks = await FrameworkDetector().detect_frameworks(workspace)

        fastapi_ext = FastAPIExtractor()
        express_ext = ExpressExtractor()
        spring_ext = SpringExtractor()
        endpoints = []

        for rel_path, source_code in file_sources.items():
            language = LanguageDetector.detect(rel_path).language
            if language == "python":
                endpoints.extend(fastapi_ext.extract_from_source(source_code, rel_path))
            elif language in ("javascript", "typescript"):
                endpoints.extend(express_ext.extract_from_source(source_code, rel_path))
            elif language == "java":
                endpoints.extend(spring_ext.extract_from_source(source_code, rel_path))

        context.data["frameworks"] = frameworks
        context.data["apis"] = endpoints
        return StageResult(success=True, message=f"Extracted {len(endpoints)} API endpoints")
