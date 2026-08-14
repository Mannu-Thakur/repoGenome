import pytest
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
import asyncio
from typing import AsyncGenerator

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()

@pytest.fixture(scope="session")
async def db_engine():
    engine = create_async_engine("postgresql+asyncpg://postgres:postgres@localhost:5432/test_db")
    yield engine
    await engine.dispose()

@pytest.fixture
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    async_session = sessionmaker(db_engine, class_=AsyncSession, expire_on_commit=False)
    async with async_session() as session:
        yield session

@pytest.fixture
def redis_mock():
    # Real implementation would use fakeredis or testcontainers
    class MockRedis:
        async def get(self, key): return None
        async def set(self, key, val): pass
    return MockRedis()

@pytest.fixture
def neo4j_session():
    # Real implementation would use testcontainers
    class MockNeo4j:
        async def execute_query(self, query, params=None): return []
    return MockNeo4j()
