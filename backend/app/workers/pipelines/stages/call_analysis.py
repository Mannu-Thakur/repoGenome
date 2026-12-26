import ast
from app.analysis.callgraph.builder import CallGraphBuilder
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class CallAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        symbols: list[dict] = context.data.get("symbols") or []

        sym_by_id = {s["id"]: s for s in symbols}
        sym_by_name: dict[str, list[dict]] = {}
        for s in symbols:
            sym_by_name.setdefault(s["name"], []).append(s)

        relations: list[dict] = []
        seen_edges: set[tuple] = set()

        for rel_path, source_code in file_sources.items():
            if not rel_path.endswith(".py"):
                continue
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
                caller_id = caller_candidates[0]["id"]

                for inner in ast.walk(node):
                    if not isinstance(inner, ast.Call):
                        continue
                    callee_name = inner.func.id if isinstance(inner.func, ast.Name) else (
                        inner.func.attr if isinstance(inner.func, ast.Attribute) else None
                    )
                    if not callee_name or callee_name == node.name:
                        continue
                    targets = sym_by_name.get(callee_name, [])
                    if not targets:
                        continue
                    callee = next((t for t in targets if t["file_path"] == rel_path), targets[0])
                    edge_key = (caller_id, callee["id"])
                    if edge_key in seen_edges:
                        continue
                    seen_edges.add(edge_key)
                    relations.append(
                        {
                            "caller_id": caller_id,
                            "callee_id": callee["id"],
                            "file_path": rel_path,
                            "line_number": getattr(inner, "lineno", node.lineno),
                            "is_ambiguous": len(targets) > 1,
                        }
                    )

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
