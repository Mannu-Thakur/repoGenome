import ast
import re
from app.analysis.callgraph.builder import CallGraphBuilder
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

_MULTI_LANG_CALL_RE = re.compile(r"""\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(""")
_MULTI_LANG_EXTS = (".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".cpp", ".cc", ".c", ".h", ".hpp")
_CALL_KEYWORDS = {
    "if", "for", "while", "switch", "catch", "return", "throw", "new",
    "typeof", "sizeof", "func", "function", "class", "interface", "struct",
    "else", "try", "finally", "defer", "go", "select", "case", "range",
    "super", "this", "self", "print", "println", "printf", "len", "make",
    "append", "delete", "close", "panic", "recover",
}


def _normalize_callee_name(raw_name: str) -> str:
    clean = (raw_name or "").strip()
    for sep in ("::", "->", "."):
        if sep in clean:
            clean = clean.rsplit(sep, 1)[-1].strip()
    return clean


def _find_enclosing_symbol(file_syms: list[dict], line_no: int) -> dict | None:
    """Return the innermost symbol (preferring functions/methods) enclosing line_no."""
    candidates = [
        s for s in file_syms
        if int(s.get("start_line", 0)) <= line_no <= int(s.get("end_line", 0))
    ]
    if not candidates:
        return None

    def _sort_key(s: dict) -> tuple[int, int]:
        stype = s["symbol_type"].value if hasattr(s.get("symbol_type"), "value") else str(s.get("symbol_type", ""))
        is_callable = 0 if stype.lower() in ("function", "method", "constructor", "route_handler") else 1
        span = int(s.get("end_line", 0)) - int(s.get("start_line", 0))
        return (is_callable, span)

    return min(candidates, key=_sort_key)


class CallAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        parsed_files: dict = context.data.get("ast") or {}
        symbols: list[dict] = context.data.get("symbols") or []

        sym_by_id = {s["id"]: s for s in symbols}
        sym_by_name: dict[str, list[dict]] = {}
        syms_by_file: dict[str, list[dict]] = {}
        for s in symbols:
            sym_by_name.setdefault(s["name"], []).append(s)
            syms_by_file.setdefault(s["file_path"], []).append(s)

        relations: list[dict] = []
        seen_edges: set[tuple] = set()

        def _record_edge(caller: dict, callee_name: str, rel_path: str, line_no: int) -> None:
            if not callee_name or callee_name == caller["name"] or callee_name in _CALL_KEYWORDS:
                return
            targets = sym_by_name.get(callee_name, [])
            if not targets:
                return
            callee = next((t for t in targets if t["file_path"] == rel_path), targets[0])
            if callee["id"] == caller["id"]:
                return
            edge_key = (caller["id"], callee["id"])
            if edge_key in seen_edges:
                return
            seen_edges.add(edge_key)
            relations.append(
                {
                    "caller_id": caller["id"],
                    "callee_id": callee["id"],
                    "file_path": rel_path,
                    "line_number": line_no,
                    "is_ambiguous": len(targets) > 1,
                }
            )

        for rel_path, source_code in file_sources.items():
            file_syms = syms_by_file.get(rel_path) or []
            if not file_syms:
                continue

            # 1. Prefer Tree-sitter extracted calls across all 6 supported languages
            parsed = parsed_files.get(rel_path)
            raw_calls = getattr(parsed, "calls", None) or []
            resolved_any = False
            for call in raw_calls:
                loc = getattr(call, "location", None)
                if not loc:
                    continue
                line_no = int(loc.start_point[0] + 1)
                caller = _find_enclosing_symbol(file_syms, line_no)
                if not caller:
                    continue
                callee_name = _normalize_callee_name(str(getattr(call, "callee_name", "") or ""))
                before_len = len(relations)
                _record_edge(caller, callee_name, rel_path, line_no)
                if len(relations) > before_len:
                    resolved_any = True

            if resolved_any:
                continue

            # 2. Fallback for Python using stdlib AST
            if rel_path.endswith(".py"):
                try:
                    tree = ast.parse(source_code, filename=rel_path)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        continue
                    caller_candidates = [s for s in sym_by_name.get(node.name, []) if s["file_path"] == rel_path]
                    if not caller_candidates:
                        continue
                    caller = caller_candidates[0]
                    for inner in ast.walk(node):
                        if not isinstance(inner, ast.Call):
                            continue
                        callee_name = inner.func.id if isinstance(inner.func, ast.Name) else (
                            inner.func.attr if isinstance(inner.func, ast.Attribute) else None
                        )
                        if callee_name:
                            _record_edge(caller, callee_name, rel_path, getattr(inner, "lineno", node.lineno))
            # 3. Fallback for JS/TS/Java/Go/C/C++ when Tree-sitter call ASTs are unavailable
            elif rel_path.endswith(_MULTI_LANG_EXTS):
                in_block_comment = False
                for line_no, raw_line in enumerate(source_code.splitlines(), start=1):
                    line = raw_line
                    if in_block_comment:
                        if "*/" in line:
                            line = line.split("*/", 1)[1]
                            in_block_comment = False
                        else:
                            continue
                    if "/*" in line:
                        prefix, _, rest = line.partition("/*")
                        if "*/" in rest:
                            line = prefix + " " + rest.split("*/", 1)[1]
                        else:
                            line = prefix
                            in_block_comment = True
                    line = line.split("//", 1)[0]
                    caller = _find_enclosing_symbol(file_syms, line_no)
                    if not caller:
                        continue
                    for m in _MULTI_LANG_CALL_RE.finditer(line):
                        callee_name = m.group(1)
                        # Skip function declaration header matching the enclosing symbol itself
                        if line_no == int(caller.get("start_line", 0)) and callee_name == caller["name"]:
                            continue
                        _record_edge(caller, callee_name, rel_path, line_no)

        builder = CallGraphBuilder()
        call_graph = await builder.build(
            relations,
            {
                sid: {"name": s["name"], "file_path": s["file_path"], "type": s["symbol_type"].value}
                for sid, s in sym_by_id.items()
            },
        )
        context.data["calls"] = relations
        context.data["call_graph"] = call_graph
        return StageResult(success=True, message=f"Resolved {len(relations)} call relations")
