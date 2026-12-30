from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neo4j import AsyncDriver

ALLOWED_REL_TYPES = frozenset(
    {
        "CALLS",
        "IMPORTS",
        "INHERITS",
        "IMPLEMENTS",
        "DEPENDS_ON",
        "USES",
        "CREATES",
        "CONTAINS",
        "RETURNS",
        "REFERENCES",
    }
)


def _sanitize_rel_pattern(rel_types: list[str] | None, default: str = "CALLS|IMPORTS|USES|DEPENDS_ON") -> str:
    if not rel_types:
        return default
    safe = [rt.upper() for rt in rel_types if isinstance(rt, str) and rt.upper() in ALLOWED_REL_TYPES]
    return "|".join(safe) if safe else default


def _clamp_depth(depth: int, minimum: int = 1, maximum: int = 10) -> int:
    return max(minimum, min(int(depth), maximum))


class DependencyQueries:
    def __init__(self, driver: "AsyncDriver") -> None:
        self.driver = driver
    
    async def find_callers(self, symbol_id: str, depth: int = 5) -> list[dict[str, object]]:
        """Find all symbols that call this symbol, up to depth."""
        safe_depth = _clamp_depth(depth, 1, 10)
        async with self.driver.session() as session:
            result = await session.run(f"""
                MATCH path = (caller:Symbol)-[:CALLS*1..{safe_depth}]->(target:Symbol {{id: $symbol_id}})
                RETURN caller, length(path) AS depth, [n in nodes(path) | n.id] AS path_ids
                ORDER BY depth
                LIMIT $limit
            """, {"symbol_id": symbol_id, "limit": 100})
            return [dict(r) async for r in result]

    async def find_dependencies(self, node_id: str, rel_types: list[str], depth: int = 3) -> list[dict[str, object]]:
        rel_pattern = _sanitize_rel_pattern(rel_types)
        safe_depth = _clamp_depth(depth, 1, 10)
        async with self.driver.session() as session:
            result = await session.run(f"""
                MATCH path = (source {{id: $node_id}})-[:{rel_pattern}*1..{safe_depth}]->(target)
                RETURN target, length(path) AS depth, type(last(relationships(path))) AS rel_type
                ORDER BY depth
                LIMIT 200
            """, {"node_id": node_id})
            return [dict(r) async for r in result]

    async def find_cycles(self, repository_version_id: str, max_length: int = 6) -> list[list[str]]:
        """Find circular dependencies using native Cypher without APOC plugins."""
        safe_max = _clamp_depth(max_length, 2, 8)
        async with self.driver.session() as session:
            result = await session.run(f"""
                MATCH path = (s:Symbol {{repository_version_id: $version_id}})-[:CALLS|IMPORTS*2..{safe_max}]->(s)
                RETURN [n IN nodes(path)[0..-1] | n.id] AS cycle
                LIMIT 100
            """, {"version_id": repository_version_id})
            seen: set[tuple[str, ...]] = set()
            cycles: list[list[str]] = []
            async for r in result:
                cycle = list(r["cycle"])
                # Rotations describe the same directed cycle. Other orderings may
                # traverse different edges even if the set of nodes is identical.
                if not cycle:
                    continue
                key = min(tuple(cycle[i:] + cycle[:i]) for i in range(len(cycle)))
                if key and key not in seen:
                    seen.add(key)
                    cycles.append(cycle)
            return cycles

    async def find_shortest_path(self, source_id: str, target_id: str) -> dict[str, object] | None:
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (source {id: $source_id}), (target {id: $target_id})
                MATCH path = shortestPath((source)-[*..10]->(target))
                RETURN [n IN nodes(path) | {id: n.id, name: n.name, labels: labels(n)}] AS nodes,
                       [r IN relationships(path) | type(r)] AS rels
                LIMIT 1
            """, {"source_id": source_id, "target_id": target_id})
            record = await result.single()
            return dict(record) if record else None
