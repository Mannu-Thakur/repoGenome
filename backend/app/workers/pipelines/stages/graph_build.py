import uuid
import networkx as nx
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class GraphBuildStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        symbols: list[dict] = context.data.get("symbols") or []
        calls: list[dict] = context.data.get("calls") or []
        apis = context.data.get("apis") or []
        db_entities = context.data.get("database") or []
        events: list[dict] = context.data.get("events") or []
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

        persisted_apis: list[tuple[dict, str | None]] = []
        seen_channels: set[str] = set()
        if session is not None and version_id:
            from app.domain.models import ApiEndpoint, DatabaseEntity, Dependency, EventChannel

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
                    ep_id = uuid.uuid4()
                    session.add(
                        ApiEndpoint(
                            id=ep_id,
                            repository_version_id=version_uuid,
                            path=ep.path,
                            method=method,
                            handler_symbol_id=handler_sym_id,
                        )
                    )
                    persisted_apis.append(
                        (
                            {
                                "id": str(ep_id),
                                "path": ep.path,
                                "method": method,
                                "repository_version_id": str(version_uuid),
                            },
                            str(handler_sym_id) if handler_sym_id else None,
                        )
                    )
            for ent in db_entities:
                ent_name = getattr(ent, "table_name", None) or getattr(ent, "name", None)
                if not ent_name:
                    continue
                ent_sym_id = sym_by_file_name.get((getattr(ent, "file_path", ""), getattr(ent, "name", "")))
                session.add(
                    DatabaseEntity(
                        id=uuid.uuid4(),
                        repository_version_id=version_uuid,
                        name=str(ent_name)[:255],
                        symbol_id=ent_sym_id,
                    )
                )
            for ev in events:
                channel = str(ev.get("channel") or "").strip()
                if channel and channel not in seen_channels:
                    seen_channels.add(channel)
                    session.add(
                        EventChannel(
                            id=uuid.uuid4(),
                            repository_version_id=version_uuid,
                            name=channel[:255],
                        )
                    )
            await session.flush()

        # Sync to Neo4j if a live driver is supplied in context
        if neo4j_driver is not None:
            from app.infrastructure.neo4j.graph_repository import GraphRepository

            g_repo = GraphRepository(neo4j_driver)
            repo_id = str(context.data.get("repository_id") or context.job_id)
            version_str = str(version_id or "")
            await g_repo.create_or_update_repository({"id": repo_id, "version_id": version_str})

            # Create File nodes before Symbol nodes so DECLARES edges link cleanly
            unique_file_paths = sorted(
                {str(s["file_path"]) for s in symbols if s.get("file_path")}
                | {str(p) for p in (context.data.get("files") or []) if p}
            )
            file_node_id = {fp: f"{version_str}:{fp}" if version_str else fp for fp in unique_file_paths}
            if unique_file_paths:
                await g_repo.create_files(
                    [
                        {
                            "id": file_node_id[fp],
                            "repository_id": repo_id,
                            "props": {
                                "path": fp,
                                "repository_id": repo_id,
                                "repository_version_id": version_str,
                            },
                        }
                        for fp in unique_file_paths
                    ]
                )

            if symbols:
                await g_repo.create_symbols(
                    [
                        {
                            "id": str(s["id"]),
                            "file_id": file_node_id.get(s["file_path"], s["file_path"]),
                            "props": {
                                "name": s["name"],
                                "qualified_name": s["qualified_name"],
                                "file_path": s["file_path"],
                                "repository_id": repo_id,
                                "repository_version_id": version_str,
                            },
                        }
                        for s in symbols
                    ]
                )
            if edge_records:
                await g_repo.create_relationships(edge_records)
            for ep_props, handler_id in persisted_apis:
                if handler_id:
                    await g_repo.create_api_endpoint(ep_props, handler_id)

        context.data["graph"] = graph
        context.data["nodes_created"] = graph.number_of_nodes()
        context.data["edges_created"] = graph.number_of_edges()
        context.data["graph_built"] = True
        return StageResult(
            success=True,
            message=f"Built graph ({graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges)",
        )
