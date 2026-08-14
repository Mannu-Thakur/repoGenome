class DependencyQueries:
    def __init__(self, driver):
        self.driver = driver
    
    async def find_callers(self, symbol_id: str, depth: int = 5) -> list[dict]:
        """Find all symbols that call this symbol, up to depth."""
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH path = (caller:Symbol)-[:CALLS*1..$depth]->(target:Symbol {id: $symbol_id})
                RETURN caller, length(path) AS depth, [n in nodes(path) | n.id] AS path_ids
                ORDER BY depth
                LIMIT $limit
            """, {"symbol_id": symbol_id, "depth": depth, "limit": 100})
            return [dict(r) async for r in result]

    async def find_dependencies(self, node_id: str, rel_types: list[str], depth: int = 3) -> list[dict]:
        rel_pattern = '|'.join(rel_types) if rel_types else 'CALLS|IMPORTS|USES|DEPENDS_ON'
        async with self.driver.session() as session:
            result = await session.run(f"""
                MATCH path = (source {{id: $node_id}})-[:{rel_pattern}*1..$depth]->(target)
                RETURN target, length(path) AS depth, type(last(relationships(path))) AS rel_type
                ORDER BY depth
                LIMIT 200
            """, {"node_id": node_id, "depth": depth})
            return [dict(r) async for r in result]

    async def find_cycles(self, repository_version_id: str) -> list[list[str]]:
        """Find circular dependencies via SCC — returns list of cycles (each cycle is list of node ids)"""
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (s:Symbol {repository_version_id: $version_id})
                WHERE (s)-[:CALLS|IMPORTS]->()
                WITH collect(s) AS nodes
                CALL apoc.algo.scc(nodes, 'CALLS|IMPORTS')
                YIELD value
                WHERE size(value) > 1
                RETURN [n IN value | n.id] AS cycle
            """, {"version_id": repository_version_id})
            return [r["cycle"] async for r in result]

    async def find_shortest_path(self, source_id: str, target_id: str) -> list[dict] | None:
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
