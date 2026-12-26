import uuid
import networkx as nx
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class GraphBuildStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        symbols: list[dict] = context.data.get("symbols") or []
        calls: list[dict] = context.data.get("calls") or []
        apis = context.data.get("apis") or []
        session = context.data.get("db_session")
        version_id = context.repository_version_id
        neo4j_driver = context.data.get("neo4j_driver")

        graph = nx.DiGraph()
        sym_by_id = {s["id"]: s for s in symbols}
        sym_by_file_name = {(s["file_path"], s["name"]): s["id"] for s in symbols}
        for s in symbols:
            graph.add_node(str(s["id"]), name=s["name"], file_path=s["file_path"])

        edge_records: list[dict] = []
        for rel in calls:
            src_id = rel["caller_id"]
            tgt_id = rel["callee_id"]
            if src_id in sym_by_id and tgt_id in sym_by_id:
                graph.add_edge(str(src_id), str(tgt_id), type="CALLS")
                edge_records.append(
                    {"source_id": str(src_id), "target_id": str(tgt_id), "type": "CALLS", "props": {}}
                )

        if session is not None and version_id:
            from app.domain.models import Dependency, ApiEndpoint

            version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
            for rel in calls:
                src_id = rel["caller_id"]
                tgt_id = rel["callee_id"]
                if src_id in sym_by_id and tgt_id in sym_by_id:
                    session.add(
                        Dependency(
                            id=uuid.uuid4(),
                            repository_version_id=version_uuid,
                            source_symbol_id=src_id,
                            target_symbol_id=tgt_id,
                            relationship_type="CALLS",
                        )
                    )
            for ep in apis:
                handler_sym_id = sym_by_file_name.get((ep.handler.file_path, ep.handler.handler_name))
                for method in ep.http_methods:
                    session.add(
                        ApiEndpoint(
                            id=uuid.uuid4(),
                            repository_version_id=version_uuid,
                            path=ep.path,
                            method=method,
                            handler_symbol_id=handler_sym_id,
                        )
                    )
            await session.flush()

        # Sync to Neo4j if a live driver is supplied in context
        if neo4j_driver is not None:
            from app.infrastructure.neo4j.graph_repository import GraphRepository

            g_repo = GraphRepository(neo4j_driver)
            repo_id = str(context.data.get("repository_id") or context.job_id)
            await g_repo.create_or_update_repository({"id": repo_id, "version_id": str(version_id or "")})
            if symbols:
                await g_repo.create_symbols(
                    [
                        {
                            "id": str(s["id"]),
                            "file_id": s["file_path"],
                            "props": {"name": s["name"], "qualified_name": s["qualified_name"]},
                        }
                        for s in symbols
                    ]
                )
            if edge_records:
                await g_repo.create_relationships(edge_records)

        context.data["graph"] = graph
        context.data["nodes_created"] = graph.number_of_nodes()
        context.data["edges_created"] = graph.number_of_edges()
        context.data["graph_built"] = True
        return StageResult(
            success=True,
            message=f"Built graph ({graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges)",
        )
