import uuid
import networkx as nx
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class GraphBuildStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        symbols: list[dict] = context.data.get("symbols") or []
        calls: list[dict] = context.data.get("calls") or []
        imports: list[dict] = context.data.get("imports") or []
        apis = context.data.get("apis") or []
        db_entities = context.data.get("database") or []
        events: list[dict] = context.data.get("events") or []
        session = context.data.get("db_session")
        version_id = context.repository_version_id
        neo4j_driver = context.data.get("neo4j_driver")

        graph = nx.DiGraph()
        sym_by_id = {s["id"]: s for s in symbols}
        sym_by_file_name = {(s["file_path"], s["name"]): s["id"] for s in symbols}
        syms_by_file: dict[str, list[dict]] = {}
        file_by_module: dict[str, str] = {}
        for s in symbols:
            graph.add_node(str(s["id"]), name=s["name"], file_path=s["file_path"])
            fp = str(s.get("file_path") or "")
            syms_by_file.setdefault(fp, []).append(s)
            if fp:
                norm_fp = fp.replace("\\", "/")
                stem = norm_fp.rsplit(".", 1)[0]
                file_by_module[stem.replace("/", ".")] = fp
                file_by_module[stem] = fp
                file_by_module[stem.rsplit("/", 1)[-1]] = fp

        edge_records: list[dict] = []
        seen_edges: set[tuple[str, str, str]] = set()
        db_dep_rows: list[tuple[object, object, str]] = []
        for rel in calls:
            src_id = rel["caller_id"]
            tgt_id = rel["callee_id"]
            if src_id in sym_by_id and tgt_id in sym_by_id:
                edge_key = (str(src_id), str(tgt_id), "CALLS")
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    graph.add_edge(str(src_id), str(tgt_id), type="CALLS")
                    edge_records.append(
                        {"source_id": str(src_id), "target_id": str(tgt_id), "type": "CALLS", "props": {}}
                    )
                    db_dep_rows.append((src_id, tgt_id, "CALLS"))

        # Resolve intra-repo imports into IMPORTS edges between representative file symbols
        for imp in imports:
            src_file = str(imp.get("source_file") or "")
            mod = str(imp.get("module") or "").strip().lstrip(".")
            if not src_file or not mod:
                continue
            target_file = (
                file_by_module.get(mod)
                or file_by_module.get(mod.replace(".", "/"))
                or file_by_module.get(mod.rsplit(".", 1)[-1])
                or file_by_module.get(mod.rsplit("/", 1)[-1])
            )
            if not target_file or target_file == src_file:
                continue
            src_syms = syms_by_file.get(src_file) or []
            tgt_syms = syms_by_file.get(target_file) or []
            if not src_syms or not tgt_syms:
                continue
            imported_names = imp.get("names") or []
            tgt_sym = next(
                (s for s in tgt_syms if s["name"] in imported_names),
                tgt_syms[0],
            )
            src_sym = src_syms[0]
            edge_key = (str(src_sym["id"]), str(tgt_sym["id"]), "IMPORTS")
            if edge_key not in seen_edges and str(src_sym["id"]) != str(tgt_sym["id"]):
                seen_edges.add(edge_key)
                graph.add_edge(str(src_sym["id"]), str(tgt_sym["id"]), type="IMPORTS")
                edge_records.append(
                    {"source_id": str(src_sym["id"]), "target_id": str(tgt_sym["id"]), "type": "IMPORTS", "props": {}}
                )
                db_dep_rows.append((src_sym["id"], tgt_sym["id"], "IMPORTS"))

        persisted_apis: list[tuple[dict, str | None]] = []
        persisted_db_entities: list[tuple[dict, list[str], str]] = []
        persisted_events: list[tuple[dict, list[str], list[str]]] = []
        seen_channels: set[str] = set()
        event_pub_sub: dict[str, tuple[list[str], list[str]]] = {}
        if session is not None and version_id:
            from app.domain.models import ApiEndpoint, DatabaseEntity, Dependency, EventChannel

            version_uuid = uuid.UUID(str(version_id)) if not isinstance(version_id, uuid.UUID) else version_id
            for src_id, tgt_id, rel_type in db_dep_rows:
                session.add(
                    Dependency(
                        id=uuid.uuid4(),
                        repository_version_id=version_uuid,
                        source_symbol_id=src_id,
                        target_symbol_id=tgt_id,
                        relationship_type=rel_type,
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
                ent_id = uuid.uuid4()
                ent_sym_id = sym_by_file_name.get((getattr(ent, "file_path", ""), getattr(ent, "name", "")))
                session.add(
                    DatabaseEntity(
                        id=ent_id,
                        repository_version_id=version_uuid,
                        name=str(ent_name)[:255],
                        symbol_id=ent_sym_id,
                    )
                )
                raw_op = str(getattr(ent, "access_type", "read") or "read").lower()
                access_type = "write" if "write" in raw_op else "read"
                persisted_db_entities.append(
                    (
                        {
                            "id": str(ent_id),
                            "name": str(ent_name)[:255],
                            "repository_version_id": str(version_uuid),
                        },
                        [str(ent_sym_id)] if ent_sym_id else [],
                        access_type,
                    )
                )
            for ev in events:
                channel = str(ev.get("channel") or "").strip()
                if not channel:
                    continue
                pubs, subs = event_pub_sub.setdefault(channel, ([], []))
                ev_file = str(ev.get("file_path") or "")
                ev_sym_id = sym_by_file_name.get((ev_file, str(ev.get("symbol_name") or "")))
                if not ev_sym_id and ev_file and ev.get("line_number"):
                    ev_line = int(ev["line_number"])
                    for cand in syms_by_file.get(ev_file, []):
                        if int(cand.get("start_line", 0)) <= ev_line <= int(cand.get("end_line", 0)):
                            ev_sym_id = cand["id"]
                            break
                ev_pattern = str(ev.get("pattern") or "").lower()
                ev_role = str(ev.get("role") or ev.get("direction") or "").lower()
                if ev_sym_id:
                    sid_str = str(ev_sym_id)
                    if "sub" in ev_role or "consume" in ev_role or "subscribe" in ev_pattern:
                        if sid_str not in subs:
                            subs.append(sid_str)
                    else:
                        if sid_str not in pubs:
                            pubs.append(sid_str)
                if channel not in seen_channels:
                    seen_channels.add(channel)
                    ch_id = uuid.uuid4()
                    session.add(
                        EventChannel(
                            id=ch_id,
                            repository_version_id=version_uuid,
                            name=channel[:255],
                        )
                    )
                    persisted_events.append(
                        (
                            {
                                "id": str(ch_id),
                                "name": channel[:255],
                                "repository_version_id": str(version_uuid),
                            },
                            pubs,
                            subs,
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
                                "symbol_type": (
                                    s["symbol_type"].value
                                    if hasattr(s.get("symbol_type"), "value")
                                    else str(s.get("symbol_type", "function"))
                                ),
                                "file_path": s["file_path"],
                                "start_line": int(s.get("start_line", 1)),
                                "end_line": int(s.get("end_line", 1)),
                                "complexity": int(s.get("complexity", 1)),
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
            for db_props, accessor_ids, access_type in persisted_db_entities:
                await g_repo.create_db_entity(db_props, accessor_ids, access_type)
            for ev_props, pub_ids, sub_ids in persisted_events:
                await g_repo.create_event_channel(ev_props, pub_ids, sub_ids)

        context.data["graph"] = graph
        context.data["nodes_created"] = graph.number_of_nodes()
        context.data["edges_created"] = graph.number_of_edges()
        context.data["graph_built"] = True
        return StageResult(
            success=True,
            message=f"Built graph ({graph.number_of_nodes()} nodes, {graph.number_of_edges()} edges)",
        )
