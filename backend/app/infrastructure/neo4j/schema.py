from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neo4j import AsyncDriver

CONSTRAINTS = [
    "CREATE CONSTRAINT repo_id IF NOT EXISTS FOR (r:Repository) REQUIRE r.id IS UNIQUE",
    "CREATE CONSTRAINT file_id IF NOT EXISTS FOR (f:File) REQUIRE f.id IS UNIQUE",
    "CREATE CONSTRAINT symbol_id IF NOT EXISTS FOR (s:Symbol) REQUIRE s.id IS UNIQUE",
    "CREATE CONSTRAINT directory_id IF NOT EXISTS FOR (d:Directory) REQUIRE d.id IS UNIQUE",
    "CREATE CONSTRAINT api_endpoint_id IF NOT EXISTS FOR (a:ApiEndpoint) REQUIRE a.id IS UNIQUE",
    "CREATE CONSTRAINT db_entity_id IF NOT EXISTS FOR (d:DatabaseEntity) REQUIRE d.id IS UNIQUE",
    "CREATE CONSTRAINT event_channel_id IF NOT EXISTS FOR (e:EventChannel) REQUIRE e.id IS UNIQUE",
    "CREATE CONSTRAINT commit_id IF NOT EXISTS FOR (c:Commit) REQUIRE c.id IS UNIQUE",
    "CREATE CONSTRAINT test_id IF NOT EXISTS FOR (t:Test) REQUIRE t.id IS UNIQUE",
]
INDEXES = [
    "CREATE INDEX symbol_qualified_name IF NOT EXISTS FOR (s:Symbol) ON (s.qualified_name)",
    "CREATE INDEX symbol_name IF NOT EXISTS FOR (s:Symbol) ON (s.name)",
    "CREATE INDEX symbol_repo_version IF NOT EXISTS FOR (s:Symbol) ON (s.repository_version_id)",
    "CREATE INDEX file_path IF NOT EXISTS FOR (f:File) ON (f.path)",
    "CREATE INDEX api_path IF NOT EXISTS FOR (a:ApiEndpoint) ON (a.path)",
    "CREATE INDEX commit_sha IF NOT EXISTS FOR (c:Commit) ON (c.sha)",
]

async def setup_schema(driver: "AsyncDriver") -> None:
    async with driver.session() as session:
        for constraint in CONSTRAINTS:
            await session.run(constraint)
        for index in INDEXES:
            await session.run(index)
