import os

from app.core.config import settings
from app.analysis.parser.language_detector import LanguageDetector
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

IGNORED_DIRS = {
    "node_modules", ".git", "__pycache__", "venv", ".venv",
    ".pytest_cache", "dist", "build", ".mypy_cache", ".ruff_cache",
}
SUPPORTED_EXTENSIONS = set(LanguageDetector.EXTENSIONS) | {".sql"}
MAX_FILE_BYTES = 2 * 1024 * 1024  # 2MB per source file


class NormalizeStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        workspace = context.workspace_path
        if not workspace or not os.path.isdir(workspace):
            return StageResult(success=False, message="Workspace directory not found")

        changed_filter = None
        payload = context.data.get("webhook_payload")
        if isinstance(payload, dict) and payload.get("commits"):
            changed_set = set()
            for commit in payload["commits"]:
                for key in ("added", "modified"):
                    for p in commit.get(key, []) or []:
                        changed_set.add(p.replace("\\", "/"))
            if changed_set:
                changed_filter = changed_set

        workspace_real = os.path.realpath(workspace)
        files: list[str] = []
        total_bytes = 0
        budget = min(settings.workers.max_repo_size_mb, settings.workers.max_source_size_mb)
        for root, dirnames, filenames in os.walk(workspace):
            if len(os.path.relpath(root, workspace).split(os.sep)) >= 64 and dirnames:
                return StageResult(success=False, message="Directory depth limit exceeded")
            dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS and not os.path.islink(os.path.join(root, d))]
            for filename in filenames:
                ext = os.path.splitext(filename)[1].lower()
                if ext not in SUPPORTED_EXTENSIONS:
                    continue
                abs_path = os.path.join(root, filename)
                if os.path.islink(abs_path) or not os.path.isfile(abs_path):
                    continue
                try:
                    if os.path.commonpath([workspace_real, os.path.realpath(abs_path)]) != workspace_real:
                        continue
                except ValueError:
                    continue
                rel_path = os.path.relpath(abs_path, workspace).replace("\\", "/")
                if changed_filter is not None and rel_path not in changed_filter:
                    continue
                try:
                    size = os.path.getsize(abs_path)
                    if size > MAX_FILE_BYTES:
                        continue
                    with open(abs_path, "rb") as stream:
                        if b"\x00" in stream.read(8192):
                            continue
                except OSError:
                    continue
                total_bytes += size
                if total_bytes > budget * 1024 * 1024 or len(files) >= settings.workers.max_source_files:
                    return StageResult(success=False, message="Source analysis budget exceeded")
                files.append(rel_path)

        files.sort()
        context.data["files"] = files
        return StageResult(success=True, message=f"Normalized {len(files)} source files")
