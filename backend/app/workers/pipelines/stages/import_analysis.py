from typing import Any
import ast
import re
from app.analysis.parser.language_detector import LanguageDetector
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

_JS_IMPORT_RE = re.compile(r"""(?:import\s+(?:.*?\s+from\s+)?|(?:require|import)\s*\(\s*)['"]([^'"]+)['"]""")
_JAVA_IMPORT_RE = re.compile(r"""^\s*import\s+(?:static\s+)?([a-zA-Z0-9_.*]+)\s*;""")
_GO_SINGLE_IMPORT_RE = re.compile(r"""^\s*import\s+(?:[a-zA-Z0-9_.]+\s+)?["']([^"']+)["']""")
_GO_BLOCK_START_RE = re.compile(r"""^\s*import\s*\(""")
_GO_BLOCK_ENTRY_RE = re.compile(r"""^\s*(?:[a-zA-Z0-9_.]+\s+)?["']([^"']+)["']""")
_CPP_INCLUDE_RE = re.compile(r"""^\s*#\s*include\s*[<"]([^>"]+)[>"]""")


def _fallback_imports(rel_path: str, source_code: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    language = LanguageDetector.detect(rel_path).language
    if language == "python":
        try:
            tree = ast.parse(source_code, filename=rel_path)
        except SyntaxError:
            return items
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    items.append({"source_file": rel_path, "module": alias.name, "alias": alias.asname, "line": node.lineno})
            elif isinstance(node, ast.ImportFrom):
                module = "." * node.level + (node.module or "")
                names = [a.name for a in node.names]
                items.append({
                    "source_file": rel_path,
                    "module": module,
                    "names": names,
                    "aliases": {a.asname: a.name for a in node.names if a.asname},
                    "line": node.lineno,
                })
    elif language in ("typescript", "javascript"):
        for line_no, line in enumerate(source_code.splitlines(), start=1):
            for js_match in _JS_IMPORT_RE.finditer(line):
                items.append({"source_file": rel_path, "module": js_match.group(1), "line": line_no})
    elif language == "java":
        for line_no, line in enumerate(source_code.splitlines(), start=1):
            m = _JAVA_IMPORT_RE.match(line)
            if m:
                items.append({"source_file": rel_path, "module": m.group(1), "line": line_no})
    elif language == "go":
        in_block = False
        for line_no, line in enumerate(source_code.splitlines(), start=1):
            stripped = line.split("//", 1)[0].strip()
            if not stripped:
                continue
            if in_block:
                if stripped.startswith(")"):
                    in_block = False
                    continue
                m = _GO_BLOCK_ENTRY_RE.match(stripped)
                if m:
                    items.append({"source_file": rel_path, "module": m.group(1), "line": line_no})
            elif _GO_BLOCK_START_RE.match(stripped):
                in_block = True
            else:
                m = _GO_SINGLE_IMPORT_RE.match(stripped)
                if m:
                    items.append({"source_file": rel_path, "module": m.group(1), "line": line_no})
    elif language in ("cpp", "c"):
        for line_no, line in enumerate(source_code.splitlines(), start=1):
            m = _CPP_INCLUDE_RE.match(line)
            if m:
                items.append({"source_file": rel_path, "module": m.group(1), "line": line_no})
    return items


class ImportAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        parsed_files: dict[str, Any] = context.data.get("ast") or {}
        imports: list[dict[str, Any]] = []
        seen: set[tuple[object, ...]] = set()

        for rel_path, source_code in file_sources.items():
            file_items: list[dict[str, Any]] = []
            parsed = parsed_files.get(rel_path)
            raw_imports = getattr(parsed, "imports", None) or []
            for imp in raw_imports:
                mod = str(getattr(imp, "target_module", "") or "").strip()
                if not mod:
                    continue
                loc = getattr(imp, "location", None)
                line_no = int(loc.start_point[0] + 1) if loc else 1
                names = list(getattr(imp, "imported_symbols", None) or [])
                entry: dict[str, Any] = {"source_file": rel_path, "module": mod, "line": line_no}
                if names:
                    entry["names"] = names
                if getattr(imp, "aliases", None):
                    entry["aliases"] = imp.aliases
                if getattr(imp, "alias", None):
                    entry["alias"] = imp.alias
                file_items.append(entry)

            if not file_items and not getattr(parsed, "parsed_successfully", False):
                file_items = _fallback_imports(rel_path, source_code)

            for item in file_items:
                key = (item["source_file"], item["module"], int(item.get("line", 0)), tuple(item.get("names") or ()), tuple(sorted((item.get("aliases") or {}).items())), item.get("alias"))
                if key not in seen:
                    seen.add(key)
                    imports.append(item)

        context.data["imports"] = imports
        return StageResult(success=True, message=f"Analyzed {len(imports)} import statements")
