from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neo4j import AsyncDriver

from app.infrastructure.neo4j.queries.dependency_queries import _clamp_depth, _sanitize_rel_pattern


class ImpactQueries:
    def __init__(self, driver: "AsyncDriver") -> None:
        self.driver = driver
        
    async def traverse_impact(
        self,
        root_id: str,
        max_depth: int,
        rel_types: list[str],
    ) -> list[dict[str, object]]:
        rel_pattern = _sanitize_rel_pattern(rel_types, default="CALLS")
        safe_depth = _clamp_depth(max_depth, 1, 10)
        async with self.driver.session() as session:
            result = await session.run(f"""
                MATCH path = (root {{id: $root_id}})<-[:{rel_pattern}*1..{safe_depth}]-(affected)
                RETURN DISTINCT affected,
                       length(path) AS depth,
                       labels(affected) AS node_labels,
                       [r IN relationships(path) | type(r)] AS rel_path
                ORDER BY depth
                LIMIT 500
            """, {"root_id": root_id})
            return [{
                "id": r["affected"]["id"],
                "name": r["affected"].get("name", ""),
                "labels": r["node_labels"],
                "depth": r["depth"],
                "rel_path": r["rel_path"],
            } async for r in result]

    async def find_affected_tests(self, symbol_ids: list[str]) -> list[dict[str, object]]:
        async with self.driver.session() as session:
            result = await session.run("""
                UNWIND $symbol_ids AS sid
                MATCH (test:Symbol)-[:TESTS]->(s:Symbol {id: sid})
                RETURN DISTINCT test.id AS test_id, test.name AS name, test.qualified_name AS qualified_name, test.file_path AS file_path
            """, {"symbol_ids": symbol_ids})
            return [dict(r) async for r in result]

    async def find_affected_apis(self, symbol_ids: list[str]) -> list[dict[str, object]]:
        async with self.driver.session() as session:
            result = await session.run("""
                UNWIND $symbol_ids AS sid
                MATCH (api:ApiEndpoint)-[:HANDLED_BY|CALLS*0..3]->(s:Symbol {id: sid})
                RETURN DISTINCT api.id AS api_id, api.method AS method, api.path AS path
            """, {"symbol_ids": symbol_ids})
            return [dict(r) async for r in result]
