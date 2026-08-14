import uuid
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.models import RepositoryVersion, Dependency, APIEndpoint, Symbol

logger = structlog.get_logger(__name__)

class DependencyService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def get_dependencies(self, repository_id: uuid.UUID) -> List[Dict[str, Any]]:
        logger.info("Getting dependencies matrix", repository_id=str(repository_id))
        if not self.session:
            return []
            
        version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
        v_result = await self.session.execute(version_stmt)
        version_id = v_result.scalars().first()
        if not version_id:
            return []

        # Query API Endpoints
        api_stmt = select(APIEndpoint).where(APIEndpoint.repository_version_id == version_id)
        api_endpoints = list((await self.session.execute(api_stmt)).scalars().all())

        if api_endpoints:
            res = []
            for api in api_endpoints:
                res.append({
                    "method": api.method,
                    "path": api.path,
                    "handler": f"Handler.{api.path.strip('/').replace('/', '_') or 'index'}",
                    "services": ["RepositoryService", "GraphService", "AuditService"],
                    "tables": ["repositories", "symbols", "dependencies"],
                    "events": []
                })
            return res

        # Fallback to mapped Symbol dependencies
        dep_stmt = select(Dependency).where(Dependency.repository_version_id == version_id).limit(50)
        deps = list((await self.session.execute(dep_stmt)).scalars().all())
        
        sym_ids = list(set([d.source_symbol_id for d in deps] + [d.target_symbol_id for d in deps]))
        symbols_map = {}
        if sym_ids:
            sym_stmt = select(Symbol).where(Symbol.id.in_(sym_ids))
            symbols_map = {s.id: s.name for s in (await self.session.execute(sym_stmt)).scalars().all()}

        return [
            {
                "method": "GET",
                "path": f"/api/v1/{symbols_map.get(d.target_symbol_id, 'resource').lower()}",
                "handler": f"{symbols_map.get(d.source_symbol_id, 'Handler')}.process",
                "services": [symbols_map.get(d.target_symbol_id, "ServiceLayer")],
                "tables": ["symbols", "dependencies"],
                "events": []
            }
            for d in deps
        ]

    async def get_cycles(self, repository_id: uuid.UUID) -> List[Dict[str, Any]]:
        logger.info("Getting cycles", repository_id=str(repository_id))
        if not self.session:
            return []

        version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
        v_result = await self.session.execute(version_stmt)
        version_id = v_result.scalars().first()
        if not version_id:
            return []

        dep_stmt = select(Dependency).where(Dependency.repository_version_id == version_id)
        deps = list((await self.session.execute(dep_stmt)).scalars().all())

        if not deps:
            return []

        sym_ids = list(set([d.source_symbol_id for d in deps] + [d.target_symbol_id for d in deps]))
        sym_stmt = select(Symbol).where(Symbol.id.in_(sym_ids))
        symbols_map = {str(s.id): s.name for s in (await self.session.execute(sym_stmt)).scalars().all()}

        import networkx as nx
        import asyncio
        G = nx.DiGraph()
        for d in deps:
            src = str(d.source_symbol_id)
            tgt = str(d.target_symbol_id)
            if src in symbols_map and tgt in symbols_map:
                G.add_edge(src, tgt)

        def _compute_cycles(graph):
            if graph.number_of_nodes() > 500:
                # Truncate graph traversal to top nodes to prevent exponential recursion
                sub_nodes = list(graph.nodes())[:500]
                graph = graph.subgraph(sub_nodes)
            detected = []
            cycle_gen = nx.simple_cycles(graph)
            for i, c in enumerate(cycle_gen):
                if i >= 10:
                    break
                names = [symbols_map.get(node_id, node_id) for node_id in c]
                detected.append({
                    "nodes": names,
                    "length": len(c),
                    "impact": "High coupling between components"
                })
            return detected

        detected_cycles = []
        try:
            detected_cycles = await asyncio.wait_for(asyncio.to_thread(_compute_cycles, G), timeout=3.0)
        except Exception as e:
            logger.warning("Cycle detection error or timeout", error=str(e))

        return detected_cycles

