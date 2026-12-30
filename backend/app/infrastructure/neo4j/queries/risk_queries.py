from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neo4j import AsyncDriver

class RiskQueries:
    def __init__(self, driver: "AsyncDriver") -> None:
        self.driver = driver
        
    async def compute_node_metrics(self, node_id: str) -> dict[str, object]:
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (n {id: $node_id})
                OPTIONAL MATCH (n)<-[in_rels]-()
                OPTIONAL MATCH (n)-[out_rels]->()
                RETURN count(DISTINCT in_rels) AS fan_in,
                       count(DISTINCT out_rels) AS fan_out,
                       n.complexity AS complexity
            """, {"node_id": node_id})
            record = await result.single()
            return {"fan_in": record["fan_in"], "fan_out": record["fan_out"], "complexity": record["complexity"]} if record else {}

    async def get_high_degree_nodes(
        self, repository_version_id: str, min_degree: int = 10
    ) -> list[dict[str, object]]:
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (n:Symbol {repository_version_id: $version_id})
                WITH n,
                     COUNT { (n)<-[]-() } AS fan_in,
                     COUNT { (n)-[]->() } AS fan_out
                WHERE fan_in >= $min_degree OR fan_out >= $min_degree
                RETURN n.id AS id, n.name AS name, n.qualified_name AS qualified_name,
                       fan_in, fan_out, (fan_in + fan_out) AS total_degree
                ORDER BY total_degree DESC
                LIMIT 100
            """, {"version_id": repository_version_id, "min_degree": min_degree})
            return [dict(r) async for r in result]
