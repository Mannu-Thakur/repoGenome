import asyncio
from unittest.mock import patch

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.application.services.index_service import IndexService
from app.application.services.repository_service import RepositoryService
from app.core.exceptions import RepoGenomeError
from app.domain.enums import JobStatus, SourceType
from app.domain.models import Repository, RepositorySource
from app.infrastructure.postgres.base import Base
from app.schemas.repository import RepositoryCreate, RepositoryResponse


@pytest.mark.asyncio
async def test_reindex_preserves_long_branch_and_rejects_expired_archive() -> None:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    branch = "feature/" + "a" * 60
    async with factory() as session:
        with patch.object(RepositoryService, "_background_index") as background:
            repo = await RepositoryService(session).create_repository(
                RepositoryCreate(name="sample", branch=branch, source_url="https://example.org/r")
            )
            await asyncio.sleep(0)
            background.assert_awaited_once()
        repo_id = repo.id
        archive = Repository(name="zip")
        session.add(archive)
        await session.flush()
        session.add(RepositorySource(
            repository_id=archive.id, source_type=SourceType.ARCHIVE, source_url="archive.zip"
        ))
        await session.commit()
        archive_id = archive.id

    async with factory() as session:
        repos = await RepositoryService(session).list_repositories()
        response = RepositoryResponse.model_validate(next(r for r in repos if r.id == repo_id))
        assert response.branch == branch
        assert response.source_type == SourceType.GITHUB
        service = IndexService(session)
        with pytest.raises(RepoGenomeError, match="already running") as duplicate:
            await service.submit_index_job(repo_id)
        assert duplicate.value.status_code == 409
        [first] = await service.list_indexes(repo_id)
        first.status = JobStatus.COMPLETED
        await session.commit()
        with patch.object(IndexService, "run_index_job_background") as run:
            job = await service.submit_index_job(repo_id)
            await asyncio.sleep(0)
            assert job.commit_sha == "head"
            assert run.await_args.args[-1] == branch
        with pytest.raises(RepoGenomeError, match="Upload the archive") as error:
            await service.submit_index_job(archive_id)
        assert error.value.status_code == 409
        assert await service.list_indexes(archive_id) == []
    await engine.dispose()


@pytest.mark.parametrize("url", ["./repo", "file:///tmp/repo", "http://example.org/r",
                                 "https://example.org", "https://example.org:bad/r",
                                 "https://user:password@example.org/r"])
def test_reject_invalid_remote_before_indexing(url: str) -> None:
    with pytest.raises(ValueError):
        RepositoryCreate(name="test", source_url=url)


@pytest.mark.parametrize("source", [SourceType.ARCHIVE, SourceType.LOCAL])
def test_local_sources_require_their_own_ingestion_path(source: SourceType) -> None:
    with pytest.raises(ValueError):
        RepositoryCreate(name="test", source_url="https://example.org/r", source_type=source)
