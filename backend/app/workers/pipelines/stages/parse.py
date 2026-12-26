import asyncio
import hashlib
import os
from app.analysis.symbols.extractor import SymbolExtractor
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


def _parse_files_sync(
    workspace: str,
    files: list[str],
    version_id: str,
) -> tuple[dict[str, str], dict[str, str], dict[str, object]]:
    file_sources: dict[str, str] = {}
    file_hashes: dict[str, str] = {}
    parsed_files: dict[str, object] = {}

    for rel_path in files:
        abs_path = os.path.join(workspace, rel_path) if workspace else ""
        if not abs_path or not os.path.isfile(abs_path):
            continue
        try:
            with open(abs_path, "r", encoding="utf-8", errors="ignore") as f:
                source_code = f.read()
        except OSError:
            continue

        file_sources[rel_path] = source_code
        file_hashes[rel_path] = hashlib.sha256(source_code.encode("utf-8")).hexdigest()
        try:
            parsed_files[rel_path] = SymbolExtractor.extract(source_code, rel_path, version_id)
        except Exception:
            continue

    return file_sources, file_hashes, parsed_files


class ParseStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        workspace = context.workspace_path or ""
        files: list[str] = context.data.get("files") or []
        version_id = str(context.repository_version_id or "local")

        file_sources, file_hashes, parsed_files = await asyncio.to_thread(
            _parse_files_sync, workspace, files, version_id
        )

        context.data["file_sources"] = file_sources
        context.data["file_hashes"] = file_hashes
        context.data["ast"] = parsed_files
        return StageResult(success=True, message=f"Parsed {len(parsed_files)} source files")
