from collections.abc import AsyncIterator
from types import TracebackType
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from app.core.config import settings
import app.domain.models  # ensure models registered
from app.infrastructure.postgres.base import Base

_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None

def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        import os
        db_url = settings.database.url or os.environ.get("DATABASE_URL") or "sqlite+aiosqlite:///./repogenome.db"

        if "sqlite" in db_url:
            _engine = create_async_engine(
                db_url,
                echo=False,
            )
        else:
            _engine = create_async_engine(
                db_url,
                pool_size=settings.database.pool_size,
                max_overflow=settings.database.max_overflow,
                pool_timeout=settings.database.pool_timeout,
                pool_recycle=settings.database.pool_recycle,
                pool_pre_ping=True,
                echo=settings.debug,
            )
    return _engine

async def init_db() -> None:
    from sqlalchemy import text

    engine = get_engine()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        if engine.dialect.name == "sqlite":
            version_cols = (await conn.execute(text("PRAGMA table_info(repository_versions)"))).fetchall()
            if "git_commits" not in {row[1] for row in version_cols}:
                await conn.execute(text("ALTER TABLE repository_versions ADD COLUMN git_commits JSON"))
            cols = (await conn.execute(text("PRAGMA table_info(chat_sessions)"))).fetchall()
            col_names = {row[1] for row in cols}
            if "repository_id" not in col_names:
                await conn.execute(
                    text("ALTER TABLE chat_sessions ADD COLUMN repository_id VARCHAR(36)")
                )
                await conn.execute(
                    text(
                        "CREATE INDEX IF NOT EXISTS ix_chat_sessions_repository_id "
                        "ON chat_sessions (repository_id)"
                    )
                )
    
    if settings.app_env != "development":
        return
    # Auto-index initial codebase repository
    try:
        from app.application.services.indexer import CodebaseIndexer
        async with get_session_factory()() as session:
            indexer = CodebaseIndexer(session)
            await indexer.ensure_default_repository()
    except Exception as e:
        import structlog
        structlog.get_logger(__name__).error("Failed auto-indexing default repository", error=str(e))


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autocommit=False,
            autoflush=False,
        )
    return _session_factory

async def dispose_engine() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
        _engine = None
    _session_factory = None

async def get_db() -> AsyncIterator[AsyncSession]:
    async with get_session_factory()() as session:
        yield session


async def check_db_health() -> tuple[bool, float]:
    """Returns (is_healthy, latency_ms). Used by health endpoint."""
    import time
    from sqlalchemy import text
    start = time.monotonic()
    try:
        async with get_session_factory()() as session:
            await session.execute(text('SELECT 1'))
        return True, (time.monotonic() - start) * 1000
    except Exception:
        return False, -1.0

# Alias for background tasks that need to open their own DB sessions independently
# Usage: async with AsyncSessionLocal() as session: ...
class AsyncSessionLocal:
    """Context manager alias for get_session_factory()()."""
    def __init__(self) -> None:
        self._session: AsyncSession | None = None

    async def __aenter__(self) -> AsyncSession:
        self._session = get_session_factory()()
        return await self._session.__aenter__()

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._session is not None:
            session = self._session
            self._session = None
            await session.__aexit__(exc_type, exc, traceback)
        return None
