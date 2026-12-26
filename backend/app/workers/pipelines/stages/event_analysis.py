import re
from app.analysis.event_analysis.detector import EventDetector
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

_EVENT_CALL_RE = re.compile(
    r"""(?:\.publish|\.emit|\.delay|\.apply_async|\.subscribe|@celery_app\.task)\s*\(\s*['"]?([a-zA-Z0-9_:\.\-]+)?""",
)


class EventAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        workspace = context.workspace_path

        event_frameworks: list[str] = []
        if workspace:
            event_frameworks = await EventDetector().detect_event_frameworks(workspace)

        events: list[dict] = []
        for rel_path, source_code in file_sources.items():
            for line_no, line in enumerate(source_code.splitlines(), start=1):
                for m in _EVENT_CALL_RE.finditer(line):
                    events.append(
                        {
                            "file_path": rel_path,
                            "line_number": line_no,
                            "pattern": m.group(0).split("(")[0].strip(),
                            "channel": m.group(1) or "",
                        }
                    )

        context.data["event_frameworks"] = event_frameworks
        context.data["events"] = events
        return StageResult(success=True, message=f"Detected {len(events)} event channel references")
