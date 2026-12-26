import os
from app.analysis.parser.language_detector import LanguageDetector
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class LanguageDetectStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        workspace = context.workspace_path or ""
        files: list[str] = context.data.get("files") or []
        languages: dict[str, str] = {}

        for rel_path in files:
            sample = ""
            abs_path = os.path.join(workspace, rel_path) if workspace else ""
            if abs_path and os.path.isfile(abs_path):
                try:
                    with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
                        sample = f.read(4096)
                except OSError:
                    sample = ""
            detection = LanguageDetector.detect(rel_path, sample)
            languages[rel_path] = (detection.language or "unknown").lower()

        context.data["languages"] = languages
        return StageResult(success=True, message=f"Detected languages for {len(languages)} files")
