from typing import Any
from neo4j import AsyncDriver

class GraphRepository:
    def __init__(self, driver: AsyncDriver):
        self.driver = driver

    async def create_or_update_repository(self, repo_data: dict[str, Any]) -> None:
        async with self.driver.session() as session:
            await session.run("""
                MERGE (r:Repository {id: $id})
                SET r += $props
            """, {"id": repo_data["id"], "props": repo_data})
    
    async def create_files(self, files: list[dict[str, Any]]) -> int:
        """Batch create File nodes. Returns number created/merged."""
        async with self.driver.session() as session:
            result = await session.run("""
                UNWIND $files AS f
                MERGE (file:File {id: f.id})
                SET file += f.props
                WITH file, f
                MATCH (r:Repository {id: f.repository_id})
                MERGE (r)-[:CONTAINS]->(file)
                RETURN count(file) AS created
            """, {"files": files})
            record = await result.single()
            return int(record["created"]) if record else 0

    async def create_symbols(self, symbols: list[dict[str, Any]]) -> int:
        """Batch create Symbol nodes linked to Files."""
        async with self.driver.session() as session:
            result = await session.run("""
                UNWIND $symbols AS s
                MERGE (sym:Symbol {id: s.id})
                SET sym += s.props
                WITH sym, s
                MATCH (f:File {id: s.file_id})
                MERGE (f)-[:DECLARES]->(sym)
                RETURN count(sym) AS created
            """, {"symbols": symbols})
            record = await result.single()
            return int(record["created"]) if record else 0
    
    async def create_relationships(self, relationships: list[dict[str, Any]]) -> int:
        """Batch create relationships. Each dict: {source_id, target_id, type, props}
        Fixed: replaced apoc.merge.relationship (requires APOC plugin) with native
        Cypher FOREACH + CASE pattern. All relationship types are whitelisted.
        """
        # Whitelist of allowed relationship types to prevent Cypher injection
        ALLOWED_REL_TYPES = {
            'CALLS', 'IMPORTS', 'INHERITS', 'IMPLEMENTS', 'DEPENDS_ON',
            'USES', 'CREATES', 'CONTAINS', 'RETURNS', 'REFERENCES'
        }
        safe_rels = [
            r for r in relationships
            if str(r.get('type', '')).upper() in ALLOWED_REL_TYPES
        ]
        if not safe_rels:
            return 0

        # Group by type to use static rel type labels in Cypher (no dynamic rel types in Neo4j)
        from collections import defaultdict
        by_type: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for r in safe_rels:
            by_type[r['type'].upper()].append(r)

        total = 0
        async with self.driver.session() as session:
            for rel_type, rels in by_type.items():
                # Build static query per type — safe because rel_type is from whitelist
                query = f"""
                    UNWIND $rels AS rel
                    MATCH (source:Symbol {{id: rel.source_id}})
                    MATCH (target:Symbol {{id: rel.target_id}})
                    MERGE (source)-[r:{rel_type}]->(target)
                    SET r += rel.props
                    RETURN count(r) AS created
                """
                result = await session.run(query, {"rels": rels})
                record = await result.single()
                total += record["created"] if record else 0
        return total
    
    async def create_api_endpoint(self, endpoint: dict[str, Any], handler_symbol_id: str) -> None:
        async with self.driver.session() as session:
            await session.run("""
                MERGE (a:ApiEndpoint {id: $id})
                SET a += $props
                WITH a
                MATCH (s:Symbol {id: $handler_id})
                MERGE (a)-[:HANDLED_BY]->(s)
            """, {"id": endpoint["id"], "props": endpoint, "handler_id": handler_symbol_id})

    async def create_db_entity(self, entity: dict[str, Any], accessor_symbol_ids: list[str], access_type: str) -> None:
        # Validate access_type strictly against whitelist to prevent Cypher injection
        ALLOWED_ACCESS_TYPES = {'read': 'READS_FROM', 'write': 'WRITES_TO'}
        key = str(access_type).strip().lower()
        if key not in ALLOWED_ACCESS_TYPES:
            raise ValueError(f"Unsupported database access_type: {access_type!r}. Expected 'read' or 'write'.")
        rel_type = ALLOWED_ACCESS_TYPES[key]
        query = f"""
            MERGE (db:DatabaseEntity {{id: $id}})
            SET db += $props
            WITH db
            UNWIND $symbol_ids AS sid
            MATCH (s:Symbol {{id: sid}})
            MERGE (s)-[:{rel_type}]->(db)
        """
        async with self.driver.session() as session:
            await session.run(query, {"id": entity["id"], "props": entity, "symbol_ids": accessor_symbol_ids})

    async def create_event_channel(self, channel: dict[str, Any], publisher_ids: list[str], subscriber_ids: list[str]) -> None:
        # Fixed: original single Cypher query had a scope bug — after the first UNWIND for
        # publishers, the second WITH e + UNWIND for subscribers lost the publisher context,
        # causing subscriber relationships to be silently skipped. Split into two queries.
        async with self.driver.session() as session:
            await session.run("""
                MERGE (e:EventChannel {id: $id})
                SET e += $props
            """, {"id": channel["id"], "props": channel})

            if publisher_ids:
                await session.run("""
                    MATCH (e:EventChannel {id: $id})
                    UNWIND $pub_ids AS pid
                    MATCH (p:Symbol {id: pid})
                    MERGE (p)-[:PUBLISHES]->(e)
                """, {"id": channel["id"], "pub_ids": publisher_ids})

            if subscriber_ids:
                await session.run("""
                    MATCH (e:EventChannel {id: $id})
                    UNWIND $sub_ids AS sid
                    MATCH (s:Symbol {id: sid})
                    MERGE (e)-[:SUBSCRIBED_BY]->(s)
                """, {"id": channel["id"], "sub_ids": subscriber_ids})

    async def link_tests_to_symbols(self, test_links: list[dict[str, Any]]) -> None:
        """test_links: [{test_symbol_id, production_symbol_id}]"""
        async with self.driver.session() as session:
            await session.run("""
                UNWIND $links AS lnk
                MATCH (test:Symbol {id: lnk.test_symbol_id})
                MATCH (prod:Symbol {id: lnk.production_symbol_id})
                MERGE (test)-[:TESTS]->(prod)
            """, {"links": test_links})

    async def delete_repository_graph(self, repository_version_id: str) -> None:
        """Delete all nodes for a repository version."""
        async with self.driver.session() as session:
            await session.run("""
                MATCH (n {repository_version_id: $version_id})
                DETACH DELETE n
            """, {"version_id": repository_version_id})

    async def get_graph_stats(self, repository_version_id: str) -> dict[str, int]:
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (n {repository_version_id: $version_id})
                RETURN labels(n)[0] AS label, count(n) AS count
            """, {"version_id": repository_version_id})
            stats = {}
            async for record in result:
                label = record["label"]
                if label is not None:
                    stats[label] = record["count"]
            return stats
