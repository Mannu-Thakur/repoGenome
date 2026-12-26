import asyncio
import re
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.domain.enums import JobStatus, JobTrigger, JobType
from app.domain.models import (
    ApiEndpoint,
    DatabaseEntity,
    Dependency,
    EmbeddingReference,
    EventChannel,
    FileRecord,
    IndexJob,
    Repository,
    RepositoryVersion,
    Symbol,
)
from app.infrastructure.postgres.base import Base
from app.workers.pipelines.index_pipeline import IndexPipeline


def _create_temp_repo(workspace: Path) -> None:
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "app_routes.py").write_text(
        """
from fastapi import APIRouter
from sqlalchemy.orm import Mapped, mapped_column

router = APIRouter()

class Base:
    pass

class OrderModel(Base):
    __tablename__ = "orders"
    id: Mapped[int] = mapped_column(primary_key=True)

def save_order():
    publisher.publish("order.created")
    return True

@router.post("/orders")
def create_order():
    return save_order()
""",
        encoding="utf-8",
    )
    (workspace / "test_orders.py").write_text(
        "def test_create_order():\n    assert True\n",
        encoding="utf-8",
    )


def test_full_indexing_pipeline(tmp_path: Path):
    """End-to-end 16-stage IndexPipeline test against an isolated SQLite DB and temp repo."""
    workspace = tmp_path / "sample_repo"
    _create_temp_repo(workspace)
    db_file = tmp_path / "integration_pipeline.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="integration-sample")
            ver = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="int001")
            job = IndexJob(
                id=uuid.uuid4(),
                repository_id=repo.id,
                job_type=JobType.FULL,
                trigger=JobTrigger.MANUAL,
                commit_sha="int001",
                status=JobStatus.QUEUED,
            )
            session.add_all([repo, ver, job])
            await session.commit()

            ctx = await IndexPipeline().execute(
                job_id=str(job.id),
                workspace_path=str(workspace),
                repository_id=str(repo.id),
                repository_version_id=str(ver.id),
                db_session=session,
            )

            files = list((await session.execute(select(FileRecord).where(FileRecord.repository_version_id == ver.id))).scalars().all())
            symbols = list((await session.execute(select(Symbol).where(Symbol.repository_version_id == ver.id))).scalars().all())
            apis = list((await session.execute(select(ApiEndpoint).where(ApiEndpoint.repository_version_id == ver.id))).scalars().all())
            db_ents = list((await session.execute(select(DatabaseEntity).where(DatabaseEntity.repository_version_id == ver.id))).scalars().all())
            events = list((await session.execute(select(EventChannel).where(EventChannel.repository_version_id == ver.id))).scalars().all())
            emb_refs = list((await session.execute(select(EmbeddingReference).where(EmbeddingReference.repository_version_id == ver.id))).scalars().all())
            deps = list((await session.execute(select(Dependency).where(Dependency.repository_version_id == ver.id))).scalars().all())
            refreshed_job = (await session.execute(select(IndexJob).where(IndexJob.id == job.id))).scalars().first()

            assert len(files) == 2
            assert len(symbols) >= 4
            assert any(a.method == "POST" and a.path == "/orders" for a in apis)
            assert any(e.name == "orders" for e in db_ents)
            assert any(c.name == "order.created" for c in events)
            assert len(emb_refs) == len(symbols)
            assert len(deps) >= 1
            assert ctx.data.get("graph_built") is True
            assert refreshed_job is not None
            assert refreshed_job.status == JobStatus.COMPLETED
            assert refreshed_job.progress == 100

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())
