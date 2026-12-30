from typing import Any, Dict, List, Optional, Tuple
import uuid
import networkx as nx
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.analysis.architecture.algorithms import ArchitectureAlgorithms
from app.analysis.architecture.layer_validator import LayerValidator
from app.analysis.architecture.smell_detector import SmellDetector
from app.domain.models import ApiEndpoint, Dependency, FileRecord, Repository, RepositoryVersion, Symbol

logger = structlog.get_logger(__name__)

DEFAULT_LAYER_CONFIG: Dict[str, List[str]] = {
    "api": ["application", "service", "schema", "core"],
    "application": ["domain", "infrastructure", "analysis", "core"],
    "service": ["domain", "infrastructure", "repository", "core"],
    "analysis": ["domain", "core"],
    "domain": ["core"],
    "infrastructure": ["domain", "core"],
}


class ArchitectureService:
    def __init__(self, session: Optional[AsyncSession] = None) -> None:
        self.session = session

    async def _load_graph_context(
        self,
        repository_id: uuid.UUID,
    ) -> Tuple[nx.DiGraph, Dict[str, Symbol], Dict[uuid.UUID, str]]:
        graph = nx.DiGraph()
        symbols_by_id: Dict[str, Symbol] = {}
        files_map: Dict[uuid.UUID, str] = {}
        if not self.session:
            return graph, symbols_by_id, files_map

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        version_id = (await self.session.execute(version_stmt)).scalars().first()
        if not version_id:
            return graph, symbols_by_id, files_map

        symbols = list(
            (await self.session.execute(select(Symbol).where(Symbol.repository_version_id == version_id)))
            .scalars()
            .all()
        )
        deps = list(
            (await self.session.execute(select(Dependency).where(Dependency.repository_version_id == version_id)))
            .scalars()
            .all()
        )
        file_ids = list({s.file_id for s in symbols if s.file_id})
        if file_ids:
            files = list(
                (await self.session.execute(select(FileRecord).where(FileRecord.id.in_(file_ids))))
                .scalars()
                .all()
            )
            files_map = {f.id: f.path for f in files}

        for sym in symbols:
            sid = str(sym.id)
            symbols_by_id[sid] = sym
            graph.add_node(sid, name=sym.name, file_path=files_map.get(sym.file_id, ""))

        handler_ids = await self.session.scalars(
            select(ApiEndpoint.handler_symbol_id).where(
                ApiEndpoint.repository_version_id == version_id,
                ApiEndpoint.handler_symbol_id.is_not(None),
            )
        )
        for handler_id in handler_ids:
            if str(handler_id) in graph:
                graph.nodes[str(handler_id)]["is_api_handler"] = True

        for dep in deps:
            src = str(dep.source_symbol_id)
            tgt = str(dep.target_symbol_id)
            if src in symbols_by_id and tgt in symbols_by_id:
                graph.add_edge(src, tgt)

        return graph, symbols_by_id, files_map

    async def get_metrics(self, repository_id: uuid.UUID, top_n: int = 10) -> Dict[str, Any]:
        safe_top_n = max(1, min(int(top_n), 100))
        graph, symbols_by_id, files_map = await self._load_graph_context(repository_id)
        node_count = graph.number_of_nodes()
        edge_count = graph.number_of_edges()
        if node_count == 0:
            return {
                "repository_id": str(repository_id),
                "node_count": 0,
                "edge_count": 0,
                "cycle_groups": [],
                "communities": [],
                "top_central": [],
                "top_fan_in": [],
                "top_fan_out": [],
            }

        algos = ArchitectureAlgorithms(graph)
        degree = algos.compute_degree_centrality()
        betweenness = algos.compute_betweenness_centrality() if node_count <= 250 else {}
        fan_in = algos.compute_fan_in()
        fan_out = algos.compute_fan_out()
        sccs = algos.find_strongly_connected_components()

        communities_raw: List[set[str]] = []
        if node_count > 0:
            try:
                communities_raw = algos.detect_communities()
            except Exception as err:
                logger.debug("Community detection skipped", error=str(err))

        def _node_entry(node_id: str, metric_value: float | int) -> Dict[str, Any]:
            sym = symbols_by_id.get(node_id)
            return {
                "id": node_id,
                "name": sym.name if sym else node_id,
                "file_path": files_map.get(sym.file_id, "") if sym and sym.file_id else "",
                "value": round(float(metric_value), 4),
            }

        top_central = [
            {
                **_node_entry(nid, deg),
                "betweenness": round(float(betweenness.get(nid, 0.0)), 4),
            }
            for nid, deg in sorted(degree.items(), key=lambda kv: kv[1], reverse=True)[:safe_top_n]
        ]
        top_fan_in = [
            _node_entry(nid, val)
            for nid, val in sorted(fan_in.items(), key=lambda kv: kv[1], reverse=True)[:safe_top_n]
        ]
        top_fan_out = [
            _node_entry(nid, val)
            for nid, val in sorted(fan_out.items(), key=lambda kv: kv[1], reverse=True)[:safe_top_n]
        ]

        cycle_groups = [
            [symbols_by_id[nid].name if nid in symbols_by_id else nid for nid in sorted(comp)]
            for comp in sccs[:20]
        ]
        communities = [
            {
                "id": idx + 1,
                "size": len(comm),
                "members": [
                    symbols_by_id[nid].name if nid in symbols_by_id else nid
                    for nid in sorted(comm)[:25]
                ],
            }
            for idx, comm in enumerate(sorted(communities_raw, key=len, reverse=True)[:20])
        ]

        return {
            "repository_id": str(repository_id),
            "node_count": node_count,
            "edge_count": edge_count,
            "cycle_groups": cycle_groups,
            "communities": communities,
            "top_central": top_central,
            "top_fan_in": top_fan_in,
            "top_fan_out": top_fan_out,
        }

    async def get_smells(self, repository_id: uuid.UUID) -> Dict[str, Any]:
        graph, symbols_by_id, files_map = await self._load_graph_context(repository_id)
        if graph.number_of_nodes() == 0:
            return {"repository_id": str(repository_id), "total": 0, "smells": []}

        algos = ArchitectureAlgorithms(graph)
        smells = SmellDetector(graph, algos).run_all()
        formatted: List[Dict[str, Any]] = []
        for smell in smells:
            sym = symbols_by_id.get(smell.node)
            name = sym.name if sym else smell.node
            file_path = files_map.get(sym.file_id, "") if sym and sym.file_id else ""
            formatted.append(
                {
                    "smell_type": smell.smell_type,
                    "node_id": smell.node,
                    "name": name,
                    "file_path": file_path,
                    "severity": smell.severity.upper(),
                    "description": smell.description.replace(smell.node, name) if sym else smell.description,
                }
            )
        return {
            "repository_id": str(repository_id),
            "total": len(formatted),
            "smells": formatted,
        }

    async def validate_layers(
        self,
        repository_id: uuid.UUID,
        layer_config: Optional[Dict[str, List[str]]] = None,
    ) -> Dict[str, Any]:
        graph, symbols_by_id, files_map = await self._load_graph_context(repository_id)
        active_config = layer_config or DEFAULT_LAYER_CONFIG
        if graph.number_of_edges() == 0:
            return {
                "repository_id": str(repository_id),
                "layer_config": active_config,
                "total_violations": 0,
                "violations": [],
            }

        def _label(node_id: str) -> str:
            sym = symbols_by_id.get(node_id)
            if not sym:
                return node_id
            fp = files_map.get(sym.file_id, "") if sym.file_id else ""
            return f"{fp}:{sym.name}" if fp else sym.qualified_name

        edges = [(_label(src), _label(tgt)) for src, tgt in graph.edges()]
        violations = LayerValidator(active_config).validate_dependencies(edges)
        return {
            "repository_id": str(repository_id),
            "layer_config": active_config,
            "total_violations": len(violations),
            "violations": [
                {
                    "source_layer": v.source_layer,
                    "target_layer": v.target_layer,
                    "source_node": v.source_node,
                    "target_node": v.target_node,
                    "description": v.description,
                }
                for v in violations
            ],
        }
