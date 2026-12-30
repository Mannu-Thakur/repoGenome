from collections import defaultdict, deque
import re
import uuid
from typing import Dict, Any, List, Optional
import structlog
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import ApiEndpoint, Repository, RepositoryVersion, Symbol, Dependency, FileRecord

logger = structlog.get_logger(__name__)

_TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:__tests__|tests?|spec|specs)/|(?:^|/)test_[^/]+$|(?:_test|_spec|\.test|\.spec)\.[^/]+$",
    re.IGNORECASE,
)


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _is_test_file(path: str) -> bool:
    return bool(_TEST_PATH_RE.search(path.replace("\\", "/")))


def _classify_component_type(symbol_type: str, file_path: str) -> str:
    st_lower = symbol_type.lower()
    fp_lower = file_path.lower()
    if any(k in st_lower for k in ("route", "handler", "api", "endpoint")) or "/api/" in fp_lower:
        return "api"
    if any(k in st_lower for k in ("class", "service", "controller")) or "service" in fp_lower:
        return "service"
    if "model" in st_lower or "/models/" in fp_lower or "repository" in fp_lower:
        return "database"
    return "file"


class ImpactService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def calculate_impact(self, repository_id: uuid.UUID, changes: Dict[str, Any]) -> Dict[str, Any]:
        logger.info("Calculating impact", repository_id=str(repository_id), changes=changes)
        target_name = str(changes.get("target") or changes.get("symbol") or "").strip()
        try:
            depth = max(1, min(int(changes.get("depth", 3)), 6))
        except (TypeError, ValueError):
            depth = 3

        if not target_name:
            return {
                "repository_id": str(repository_id),
                "target": "",
                "score": 0,
                "score_percentage": 0,
                "risk_level": "NONE",
                "affected_components": [],
                "affected_tests": [],
                "affected_symbols_count": 0,
                "found_target": False,
                "summary": "No target symbol or API specified.",
            }

        seed_symbols: List[Symbol] = []
        version_id: Optional[uuid.UUID] = None
        all_symbols_by_id: Dict[uuid.UUID, Symbol] = {}
        files_map: Dict[uuid.UUID, str] = {}
        adjacency: Dict[uuid.UUID, List[uuid.UUID]] = defaultdict(list)

        if self.session:
            version_stmt = (
                select(RepositoryVersion.id)
                .join(Repository, RepositoryVersion.repository_id == Repository.id)
                .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
                .order_by(RepositoryVersion.created_at.desc())
            )
            version_id = (await self.session.execute(version_stmt)).scalars().first()

            if version_id:
                # Resolve an explicit HTTP method and path to its indexed handler.
                route = re.fullmatch(r"([a-zA-Z]+)\s+(/\S*)", target_name)
                if route:
                    method, path = route.groups()
                    handlers = (
                        select(Symbol)
                        .join(ApiEndpoint, ApiEndpoint.handler_symbol_id == Symbol.id)
                        .where(
                            Symbol.repository_version_id == version_id,
                            ApiEndpoint.repository_version_id == version_id,
                            ApiEndpoint.method.ilike(method),
                            ApiEndpoint.path == path,
                        )
                    )
                    seed_symbols = list((await self.session.scalars(handlers)).unique().all())

                try:
                    target_uuid = uuid.UUID(target_name)
                    sym_stmt = select(Symbol).where(
                        Symbol.repository_version_id == version_id,
                        Symbol.id == target_uuid,
                    )
                    seed_symbols = list((await self.session.execute(sym_stmt)).scalars().all())
                except (ValueError, AttributeError):
                    pass

                if not seed_symbols and not route:
                    sym_stmt = select(Symbol).where(
                        Symbol.repository_version_id == version_id,
                        or_(
                            Symbol.qualified_name == target_name,
                            Symbol.name == target_name,
                        ),
                    )
                    seed_symbols = list((await self.session.execute(sym_stmt)).scalars().all())

                if not seed_symbols and not route:
                    escaped_target = _escape_like(target_name)
                    sym_stmt = select(Symbol).where(
                        Symbol.repository_version_id == version_id,
                        or_(
                            Symbol.qualified_name.ilike(f"%{escaped_target}%", escape="\\"),
                            Symbol.name.ilike(f"%{escaped_target}%", escape="\\"),
                        ),
                    )
                    seed_symbols = list((await self.session.execute(sym_stmt)).scalars().all())

                if not seed_symbols and not route:
                    # Support clicking file paths (e.g., from RiskAnalysisView or ApiMatrixView)
                    normalized_target = target_name.replace("\\", "/")
                    escaped_path = _escape_like(normalized_target)
                    file_match_stmt = select(FileRecord.id).where(
                        FileRecord.repository_version_id == version_id,
                        FileRecord.path.ilike(f"%{escaped_path}%", escape="\\"),
                    )
                    matched_file_ids = list((await self.session.execute(file_match_stmt)).scalars().all())
                    if matched_file_ids:
                        sym_stmt = select(Symbol).where(
                            Symbol.repository_version_id == version_id,
                            Symbol.file_id.in_(matched_file_ids),
                        )
                        seed_symbols = list((await self.session.execute(sym_stmt)).scalars().all())

                if seed_symbols:
                    # Load repository version symbols, edges, and file paths for true BFS traversal
                    all_sym_rows = list(
                        (
                            await self.session.execute(
                                select(Symbol).where(Symbol.repository_version_id == version_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    all_symbols_by_id = {s.id: s for s in all_sym_rows}

                    dep_rows = list(
                        (
                            await self.session.execute(
                                select(Dependency).where(Dependency.repository_version_id == version_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    # Traverse both outgoing dependencies and reverse callers to capture full blast radius
                    for dep in dep_rows:
                        if dep.source_symbol_id in all_symbols_by_id and dep.target_symbol_id in all_symbols_by_id:
                            adjacency[dep.target_symbol_id].append(dep.source_symbol_id)
                            adjacency[dep.source_symbol_id].append(dep.target_symbol_id)

                    file_rows = list(
                        (
                            await self.session.execute(
                                select(FileRecord).where(FileRecord.repository_version_id == version_id)
                            )
                        )
                        .scalars()
                        .all()
                    )
                    files_map = {f.id: f.path for f in file_rows}

        affected_components: List[Dict[str, Any]] = []
        affected_tests: List[Dict[str, Any]] = []

        if seed_symbols:
            # BFS over the real dependency graph up to `depth` hops
            visited_depth: Dict[uuid.UUID, int] = {}
            queue: deque[tuple[uuid.UUID, int]] = deque()
            for sym in seed_symbols:
                if sym.id not in visited_depth:
                    visited_depth[sym.id] = 0
                    queue.append((sym.id, 0))

            max_nodes = 50
            while queue:
                current_id, hop = queue.popleft()
                if hop >= depth:
                    continue
                for neighbor_id in adjacency.get(current_id, []):
                    if neighbor_id not in visited_depth:
                        visited_depth[neighbor_id] = hop + 1
                        queue.append((neighbor_id, hop + 1))

            ordered = sorted(visited_depth.items(), key=lambda kv: (kv[1], all_symbols_by_id[kv[0]].name.lower(), kv[0]))
            for sym_id, hop in ordered[:max_nodes]:
                sym = all_symbols_by_id[sym_id]
                st_val = sym.symbol_type.value if hasattr(sym.symbol_type, "value") else str(sym.symbol_type)
                real_path = files_map.get(sym.file_id, "") if sym.file_id else ""
                st_type = _classify_component_type(st_val, real_path)
                confidence = "high" if hop <= 1 else ("medium" if hop == 2 else "low")

                affected_components.append(
                    {
                        "id": str(sym.id),
                        "name": sym.name,
                        "qualified_name": sym.qualified_name,
                        "type": st_type,
                        "confidence": confidence,
                        "depth": hop,
                        "filePath": real_path,
                    }
                )

            # Match real indexed test files referencing affected symbols (whole token / Test|Spec suffix)
            test_files = sorted(p for p in files_map.values() if _is_test_file(p))
            seen_tests = set()
            for comp in affected_components:
                comp_key = comp["name"].lower()
                if len(comp_key) < 3:
                    continue
                token_re = re.compile(
                    rf"(?:^|[_\-\./]){re.escape(comp_key)}(?:$|[_\-\./]|(?:tests?|specs?)(?:$|[_\-\./]))"
                )
                for tf in test_files:
                    if tf in seen_tests:
                        continue
                    tf_base = tf.rsplit("/", 1)[-1].lower()
                    if token_re.search(tf_base):
                        seen_tests.add(tf)
                        affected_tests.append(
                            {
                                "id": f"test:{tf}",
                                "testName": tf.rsplit("/", 1)[-1],
                                "testPath": tf,
                                "confidence": "high" if comp["depth"] <= 1 else "medium",
                                "reason": f"filename matches impacted symbol '{comp['name']}'",
                            }
                        )
                        if len(affected_tests) >= 12:
                            break
                if len(affected_tests) >= 12:
                    break

        if not affected_components:
            return {
                "repository_id": str(repository_id),
                "target": target_name,
                "score": 0,
                "score_percentage": 0,
                "risk_level": "NONE",
                "affected_components": [],
                "affected_tests": [],
                "affected_symbols_count": 0,
                "found_target": False,
                "summary": f"No matching symbol or downstream dependencies found for '{target_name}' in repository graph.",
            }

        raw_score = min(95, max(10, len(ordered) * 12 + depth * 4))
        score_val = round(raw_score / 100, 2)

        if raw_score >= 80:
            risk_level = "CRITICAL"
        elif raw_score >= 50:
            risk_level = "HIGH"
        elif raw_score >= 25:
            risk_level = "MODERATE"
        else:
            risk_level = "LOW"

        summary_msg = (
            f"Modifying '{target_name}' reaches {len(ordered)} component(s) "
            f"within {depth} hop(s) and matches {len(affected_tests)} indexed test file(s)."
        )

        if len(ordered) > max_nodes:
            summary_msg += f" Showing the first {max_nodes} components and their matching tests."
        return {
            "repository_id": str(repository_id),
            "target": target_name,
            "score": score_val,
            "score_percentage": raw_score,
            "risk_level": risk_level,
            "affected_components": affected_components,
            "affected_tests": affected_tests,
            "affected_symbols_count": len(ordered),
            "truncated": len(ordered) > max_nodes,
            "found_target": True,
            "summary": summary_msg,
        }
