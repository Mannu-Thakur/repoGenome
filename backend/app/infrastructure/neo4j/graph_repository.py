from neo4j import AsyncDriver

class GraphRepository:
    def __init__(self, driver: AsyncDriver):
        self.driver = driver

    async def create_or_update_repository(self, repo_data: dict) -> None:
        async with self.driver.session() as session:
            await session.run("""
                MERGE (r:Repository {id: $id})
                SET r += $props
            """, {"id": repo_data["id"], "props": repo_data})
    
    async def create_files(self, files: list[dict]) -> int:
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
            return record["created"] if record else 0

    async def create_symbols(self, symbols: list[dict]) -> int:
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
            return record["created"] if record else 0
    
    async def create_relationships(self, relationships: list[dict]) -> int:
        """Batch create relationships. Each dict: {source_id, target_id, type, props}"""
        async with self.driver.session() as session:
            result = await session.run("""
                UNWIND $rels AS rel
                MATCH (source:Symbol {id: rel.source_id})
                MATCH (target:Symbol {id: rel.target_id})
                CALL apoc.merge.relationship(source, rel.type, {}, rel.props, target)
                YIELD rel AS created_rel
                RETURN count(created_rel) AS created
            """, {"rels": relationships})
            record = await result.single()
            return record["created"] if record else 0
    
    async def create_api_endpoint(self, endpoint: dict, handler_symbol_id: str) -> None:
        async with self.driver.session() as session:
            await session.run("""
                MERGE (a:ApiEndpoint {id: $id})
                SET a += $props
                WITH a
                MATCH (s:Symbol {id: $handler_id})
                MERGE (a)-[:HANDLED_BY]->(s)
            """, {"id": endpoint["id"], "props": endpoint, "handler_id": handler_symbol_id})

    async def create_db_entity(self, entity: dict, accessor_symbol_ids: list[str], access_type: str) -> None:
        rel_type = "READS_FROM" if access_type == "read" else "WRITES_TO"
        async with self.driver.session() as session:
            await session.run(f"""
                MERGE (db:DatabaseEntity {{id: $id}})
                SET db += $props
                WITH db
                UNWIND $symbol_ids AS sid
                MATCH (s:Symbol {{id: sid}})
                MERGE (s)-[:{rel_type}]->(db)
            """, {"id": entity["id"], "props": entity, "symbol_ids": accessor_symbol_ids})

    async def create_event_channel(self, channel: dict, publisher_ids: list[str], subscriber_ids: list[str]) -> None:
        async with self.driver.session() as session:
            await session.run("""
                MERGE (e:EventChannel {id: $id})
                SET e += $props
                WITH e
                UNWIND $pub_ids AS pid
                MATCH (p:Symbol {id: pid})
                MERGE (p)-[:PUBLISHES]->(e)
                WITH e
                UNWIND $sub_ids AS sid
                MATCH (s:Symbol {id: sid})
                MERGE (e)-[:SUBSCRIBED_BY]->(s)
            """, {"id": channel["id"], "props": channel, "pub_ids": publisher_ids, "sub_ids": subscriber_ids})

    async def link_tests_to_symbols(self, test_links: list[dict]) -> None:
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

    async def get_graph_stats(self, repository_version_id: str) -> dict:
        async with self.driver.session() as session:
            result = await session.run("""
                MATCH (n {repository_version_id: $version_id})
                RETURN labels(n)[0] AS label, count(n) AS count
            """, {"version_id": repository_version_id})
            stats = {}
            async for record in result:
                stats[record["label"]] = record["count"]
            return stats
