import ast
import re
from typing import Any
from app.workers.pipelines.stages.module_resolver import ModuleIndex, language_family, resolve_submodule
from app.analysis.callgraph.builder import CallGraphBuilder
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

_MULTI_LANG_CALL_RE = re.compile(r"""\b([a-zA-Z_][a-zA-Z0-9_]*)\s*\(""")
Record = dict[str, Any]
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


def _find_enclosing_symbol(file_syms: list[Record], line_no: int, column: int | None = None) -> Record | None:
    """Return the innermost symbol (preferring functions/methods) enclosing line_no."""
    candidates = [
        s for s in file_syms
        if int(s.get("start_line", 0)) <= line_no <= int(s.get("end_line", 0))
        and (column is None or line_no != s.get("start_line") or column >= s.get("start_column", 0))
        and (column is None or line_no != s.get("end_line") or column < s.get("end_column", column + 1))
    ]
    if not candidates:
        return None

    def _sort_key(s: Record) -> tuple[int, int]:
        stype = s["symbol_type"].value if hasattr(s.get("symbol_type"), "value") else str(s.get("symbol_type", ""))
        is_callable = 0 if stype.lower() in ("function", "method", "constructor", "route_handler") else 1
        span = int(s.get("end_line", 0)) - int(s.get("start_line", 0))
        return (is_callable, span)

    return min(candidates, key=_sort_key)


class CallAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        parsed_files: Record = context.data.get("ast") or {}
        symbols: list[Record] = context.data.get("symbols") or []

        sym_by_id = {s["id"]: s for s in symbols}
        sym_by_name: dict[str, list[Record]] = {}
        syms_by_file: dict[str, list[Record]] = {}
        for s in symbols:
            sym_by_name.setdefault(s["name"], []).append(s)
            syms_by_file.setdefault(s["file_path"], []).append(s)

        relations: list[Record] = []
        seen_edges: set[tuple[object, object]] = set()
        modules = ModuleIndex(syms_by_file)
        bindings: dict[tuple[str, str], tuple[str | None, str]] = {}
        for imp in context.data.get("imports") or []:
            source = imp["source_file"]
            module = imp["module"]
            target = modules.resolve(source, module)
            aliases = imp.get("aliases") or {}
            for name in imp.get("names") or []:
                if name not in aliases.values():
                    sub = resolve_submodule(modules, source, module, name)
                    bindings[source, name] = (sub, "*") if sub and not any(
                        s["name"] == name for s in syms_by_file.get(target or "", [])
                    ) else (target, name)
            for local, original in aliases.items():
                sub = resolve_submodule(modules, source, module, original)
                bindings[source, local] = (sub, "*") if sub and not any(
                    s["name"] == original for s in syms_by_file.get(target or "", [])
                ) else (target, original)
            if imp.get("alias"):
                bindings[source, imp["alias"]] = (target, "*")
            elif source.endswith(".py") and not imp.get("names"):
                bindings[source, module] = (target, "*")

        def _record_edge(caller: Record, raw: str, rel_path: str, line_no: int) -> None:
            callee_name = _normalize_callee_name(raw)
            if not callee_name or callee_name in _CALL_KEYWORDS:
                return
            prefix, _, _ = raw.rpartition(".")
            binding = bindings.get((rel_path, prefix or callee_name))
            if binding:
                target, original = binding
                if target is None:
                    return
                if not prefix and original == "default":
                    targets = [s for s in syms_by_file[target] if s.get("default_export")]
                else:
                    name = callee_name if prefix or original == "*" else original
                    targets = [s for s in sym_by_name.get(name, []) if s["file_path"] == target]
            else:
                targets = sym_by_name.get(callee_name, [])
                local = [s for s in targets if s["file_path"] == rel_path]
                family = language_family(rel_path)
                if family in ("python", "javascript"):
                    if prefix and prefix not in ("self", "this", "cls"):
                        return
                    targets = local
                else:
                    targets = local or [s for s in targets if language_family(s["file_path"]) == family]
                if prefix in ("self", "this", "cls"):
                    owner = caller.get("qualified_name", "").rpartition(".")[0]
                    targets = [s for s in targets if s.get("qualified_name") == f"{owner}.{callee_name}"]
            # A missing edge is preferable to an arbitrary cross-package dependency.
            if len(targets) != 1:
                return
            callee = targets[0]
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
                    "is_ambiguous": False,
                }
            )

        for rel_path, source_code in file_sources.items():
            file_syms = syms_by_file.get(rel_path) or []
            if not file_syms:
                continue

            # 1. Prefer Tree-sitter extracted calls across all 6 supported languages
            parsed = parsed_files.get(rel_path)
            raw_calls = getattr(parsed, "calls", None) or []
            for call in raw_calls:
                loc = getattr(call, "location", None)
                if not loc:
                    continue
                line_no = int(loc.start_point[0] + 1)
                caller = _find_enclosing_symbol(file_syms, line_no, int(loc.start_point[1]))
                if caller:
                    _record_edge(caller, str(getattr(call, "callee_name", "") or ""), rel_path, line_no)

            # A successful parse with no calls is meaningful, e.g. a string containing "fn()".
            if raw_calls or getattr(parsed, "parsed_successfully", False):
                continue

            # 2. Fallback for Python using stdlib AST
            if rel_path.lower().endswith(".py"):
                try:
                    tree = ast.parse(source_code, filename=rel_path)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if not isinstance(node, ast.Call):
                        continue
                    caller = _find_enclosing_symbol(file_syms, node.lineno, node.col_offset)
                    if caller and isinstance(node.func, (ast.Name, ast.Attribute)):
                        _record_edge(caller, ast.unparse(node.func), rel_path, node.lineno)
            # 3. Fallback for JS/TS/Java/Go/C/C++ when Tree-sitter call ASTs are unavailable
            elif language_family(rel_path) in ("javascript", "cpp", "java", "go"):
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
                    for m in _MULTI_LANG_CALL_RE.finditer(line):
                        caller = _find_enclosing_symbol(file_syms, line_no, m.start())
                        if not caller:
                            continue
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
