import ast
import re
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

_JS_IMPORT_RE = re.compile(r"""(?:import\s+.*?\s+from\s+|require\s*\(\s*)['"]([^'"]+)['"]""")


class ImportAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        imports: list[dict] = []

        for rel_path, source_code in file_sources.items():
            if rel_path.endswith(".py"):
                try:
                    tree = ast.parse(source_code, filename=rel_path)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.Import):
                        for alias in node.names:
                            imports.append({"source_file": rel_path, "module": alias.name, "line": node.lineno})
                    elif isinstance(node, ast.ImportFrom):
                        module = node.module or ""
                        names = [a.name for a in node.names]
                        imports.append({
                            "source_file": rel_path,
                            "module": module,
                            "names": names,
                            "line": node.lineno,
                        })
            elif rel_path.endswith((".ts", ".tsx", ".js", ".jsx")):
                for line_no, line in enumerate(source_code.splitlines(), start=1):
                    for m in _JS_IMPORT_RE.finditer(line):
                        imports.append({"source_file": rel_path, "module": m.group(1), "line": line_no})

        context.data["imports"] = imports
        return StageResult(success=True, message=f"Analyzed {len(imports)} import statements")
