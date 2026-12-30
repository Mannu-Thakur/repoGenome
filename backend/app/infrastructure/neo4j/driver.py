from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from neo4j import AsyncDriver, AsyncSession

try:
    from neo4j import AsyncGraphDatabase as _GraphFactory
except ImportError:
    AsyncGraphDatabase = None
else:
    AsyncGraphDatabase = _GraphFactory

from app.core.config import settings
import structlog
import time

logger = structlog.get_logger(__name__)
_driver: AsyncDriver | None = None

async def get_driver() -> AsyncDriver:
    global _driver
    if AsyncGraphDatabase is None:
        raise RuntimeError("Neo4j driver library is not installed")
    if _driver is None:
        candidate = AsyncGraphDatabase.driver(
            settings.neo4j.uri,
            auth=(settings.neo4j.username, settings.neo4j.password),
            max_connection_pool_size=settings.neo4j.max_connection_pool_size,
            connection_timeout=settings.neo4j.connection_timeout,
        )
        try:
            await candidate.verify_connectivity()
        except Exception:
            try:
                await candidate.close()
            except Exception:
                pass
            raise
        _driver = candidate
        logger.info('neo4j.connected', uri=settings.neo4j.uri)
    return _driver

async def close_driver() -> None:
    global _driver
    if _driver is not None:
        await _driver.close()
        _driver = None

async def get_neo4j_session() -> AsyncSession:
    driver = await get_driver()
    return driver.session()

async def check_neo4j_health() -> tuple[bool, float]:
    """Returns (is_healthy, latency_ms)"""
    start = time.monotonic()
    try:
        driver = await get_driver()
        async with driver.session() as session:
            await session.run('RETURN 1')
        return True, (time.monotonic() - start) * 1000
    except Exception as e:
        logger.warning('neo4j.health_check_failed', error=str(e))
        return False, -1.0
