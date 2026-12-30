import asyncio
from collections import defaultdict
import uuid
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import (
    ApiEndpoint,
    DatabaseEntity,
    Dependency,
    FileRecord,
    Repository,
    RepositoryVersion,
    Symbol,
)

logger = structlog.get_logger(__name__)
_IN_CHUNK_SIZE = 400


async def _fetch_by_ids(session: AsyncSession, model: Any, ids: list[uuid.UUID]) -> list[Any]:
    rows: list[Any] = []
    for start in range(0, len(ids), _IN_CHUNK_SIZE):
        chunk = ids[start : start + _IN_CHUNK_SIZE]
        rows.extend((await session.execute(select(model).where(model.id.in_(chunk)))).scalars().all())
    return rows


class DependencyService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def get_dependencies(self, repository_id: uuid.UUID) -> List[Dict[str, Any]]:
        logger.info("Getting dependencies matrix", repository_id=str(repository_id))
        if not self.session:
            return []

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        version_id = (await self.session.execute(version_stmt)).scalars().first()
        if not version_id:
            return []

        api_endpoints = list(
            (await self.session.execute(select(ApiEndpoint).where(ApiEndpoint.repository_version_id == version_id)))
            .scalars()
            .all()
        )
        db_entities = list(
            (await self.session.execute(select(DatabaseEntity).where(DatabaseEntity.repository_version_id == version_id)))
            .scalars()
            .all()
        )
        db_entity_by_sym: Dict[uuid.UUID, List[str]] = defaultdict(list)
        for ent in db_entities:
            if ent.symbol_id:
                db_entity_by_sym[ent.symbol_id].append(ent.name)
        deps = list(
            (await self.session.execute(select(Dependency).where(Dependency.repository_version_id == version_id)))
            .scalars()
            .all()
        )

        sym_ids = set()
        for api in api_endpoints:
            if api.handler_symbol_id:
                sym_ids.add(api.handler_symbol_id)
        for d in deps:
            sym_ids.add(d.source_symbol_id)
            sym_ids.add(d.target_symbol_id)

        symbols_map: Dict[uuid.UUID, Symbol] = {}
        files_map: Dict[uuid.UUID, str] = {}
        if sym_ids:
            sym_rows = await _fetch_by_ids(self.session, Symbol, list(sym_ids))
            symbols_map = {s.id: s for s in sym_rows}
            file_ids = list({s.file_id for s in sym_rows if s.file_id})
            if file_ids:
                file_rows = await _fetch_by_ids(self.session, FileRecord, file_ids)
                files_map = {f.id: f.path for f in file_rows}

        outgoing_targets: Dict[uuid.UUID, List[Symbol]] = defaultdict(list)
        for d in deps:
            tgt = symbols_map.get(d.target_symbol_id)
            if tgt:
                outgoing_targets[d.source_symbol_id].append(tgt)

        if api_endpoints:
            results: List[Dict[str, Any]] = []
            for api in api_endpoints:
                handler_sym = symbols_map.get(api.handler_symbol_id) if api.handler_symbol_id else None
                handler_name = (
                    handler_sym.qualified_name
                    if handler_sym
                    else api.path.strip("/").replace("/", "_") or "index"
                )
                services: List[str] = []
                tables: List[str] = []
                events: List[str] = []
                if handler_sym:
                    for ent_name in db_entity_by_sym.get(handler_sym.id, []):
                        if ent_name not in tables:
                            tables.append(ent_name)
                    for tgt in outgoing_targets.get(handler_sym.id, []):
                        for ent_name in db_entity_by_sym.get(tgt.id, []):
                            if ent_name not in tables:
                                tables.append(ent_name)
                        tgt_path = files_map.get(tgt.file_id, "").lower()
                        tgt_name_lower = tgt.name.lower()
                        if "model" in tgt_path or "table" in tgt_name_lower or "repository" in tgt_name_lower:
                            if tgt.name not in tables:
                                tables.append(tgt.name)
                        elif "event" in tgt_path or "queue" in tgt_name_lower or "publish" in tgt_name_lower:
                            if tgt.name not in events:
                                events.append(tgt.name)
                        else:
                            if tgt.name not in services:
                                services.append(tgt.name)

                results.append(
                    {
                        "method": api.method,
                        "path": api.path,
                        "handler": handler_name,
                        "services": services[:8],
                        "tables": tables[:8],
                        "events": events[:8],
                    }
                )
            return results

        # Fallback: derive matrix rows directly from real symbol dependencies
        results = []
        for d in deps[:50]:
            src = symbols_map.get(d.source_symbol_id)
            tgt = symbols_map.get(d.target_symbol_id)
            if not src or not tgt:
                continue
            tgt_path = files_map.get(tgt.file_id, "").lower()
            is_table = "model" in tgt_path or "schema" in tgt_path
            results.append(
                {
                    "method": d.relationship_type or "DEPENDS_ON",
                    "path": files_map.get(src.file_id, src.qualified_name),
                    "handler": src.qualified_name,
                    "services": [] if is_table else [tgt.name],
                    "tables": [tgt.name] if is_table else [],
                    "events": [],
                }
            )
        return results

    async def get_cycles(self, repository_id: uuid.UUID) -> List[Dict[str, Any]]:
        logger.info("Getting cycles", repository_id=str(repository_id))
        if not self.session:
            return []

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        version_id = (await self.session.execute(version_stmt)).scalars().first()
        if not version_id:
            return []

        deps = list(
            (await self.session.execute(select(Dependency).where(Dependency.repository_version_id == version_id)))
            .scalars()
            .all()
        )
        if not deps:
            return []

        sym_ids = list({d.source_symbol_id for d in deps} | {d.target_symbol_id for d in deps})
        symbols_map = {
            str(s.id): s.name
            for s in await _fetch_by_ids(self.session, Symbol, sym_ids)
        }

        import networkx as nx

        graph = nx.DiGraph()
        for d in deps:
            src = str(d.source_symbol_id)
            tgt = str(d.target_symbol_id)
            if src in symbols_map and tgt in symbols_map:
                graph.add_edge(src, tgt)

        def _compute_cycles(g: nx.DiGraph) -> list[dict[str, Any]]:
            detected: list[dict[str, Any]] = []
            for component in nx.strongly_connected_components(g):
                if len(component) == 1:
                    node = next(iter(component))
                    if not g.has_edge(node, node):
                        continue
                edges = nx.find_cycle(g.subgraph(component))
                cycle = [source for source, _ in edges]
                if len(detected) >= 10:
                    break
                names = [symbols_map.get(node_id, node_id) for node_id in cycle]
                detected.append(
                    {
                        "nodes": names,
                        "length": len(cycle),
                        "impact": "High coupling between components",
                    }
                )
            return detected

        detected_cycles: List[Dict[str, Any]] = []
        try:
            detected_cycles = await asyncio.wait_for(asyncio.to_thread(_compute_cycles, graph), timeout=3.0)
        except Exception as e:
            logger.warning("Cycle detection error or timeout", error=str(e))

        return detected_cycles
