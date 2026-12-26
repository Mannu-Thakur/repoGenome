import asyncio
import importlib
import uuid
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.exceptions import AnalysisError, ArchiveSecurityError
from app.domain.enums import JobStatus, JobTrigger, JobType
from app.domain.models import IndexJob, Repository
from app.infrastructure.filesystem.archive import SecureArchiveExtractor
from app.infrastructure.git.analyzer import GitAnalyzer, _validate_rev
from app.infrastructure.postgres.base import Base
from app.workers.pipelines.incremental import IncrementalPipeline
from tests.unit.test_phase6_hardening_and_pipeline import _load_worker_modules


def test_archive_extractor_blocks_runtime_zip_bomb_with_spoofed_ratio(tmp_path: Path):
    import io

    archive = tmp_path / "small.zip"
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("huge.txt", "A" * 1000)

    class _FakeInfo:
        filename = "huge.txt"
        file_size = 1000
        compress_size = 1000
        external_attr = 0

        def is_dir(self):
            return False

    class _FakeZipFile:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def infolist(self):
            return [_FakeInfo()]

        def open(self, member, mode="r"):
            # Streams 12 MB despite spoofed 1000-byte header & compress_size (>100x ratio)
            return io.BytesIO(b"A" * (12 * 1024 * 1024))

    dest = tmp_path / "out"
    with patch("app.infrastructure.filesystem.archive.zipfile.ZipFile", _FakeZipFile):
        with pytest.raises(ArchiveSecurityError, match="Actual compression ratio"):
            SecureArchiveExtractor().extract_zip(archive, dest)


def test_git_analyzer_blocks_option_injection_revisions():
    for bad in ("--output=/tmp/pwn", "-n", "HEAD..evil", "main;rm", ""):
        with pytest.raises(AnalysisError):
            _validate_rev(bad)

    assert _validate_rev("main") == "main"
    assert _validate_rev("HEAD~1") == "HEAD~1"
    assert _validate_rev("release/v1.0.0") == "release/v1.0.0"

    fake = GitAnalyzer.__new__(GitAnalyzer)
    fake.repo = MagicMock()
    with pytest.raises(AnalysisError):
        fake.get_commits("--all")
    with pytest.raises(AnalysisError):
        fake.get_changed_files("--output=/tmp/x", "HEAD")


def test_incremental_pipeline_respects_cancelled_job(tmp_path: Path):
    db_file = tmp_path / "phase14_inc.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id, job_id = uuid.uuid4(), uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_id, name="inc-repo"),
                IndexJob(
                    id=job_id,
                    repository_id=repo_id,
                    job_type=JobType.INCREMENTAL,
                    trigger=JobTrigger.WEBHOOK,
                    commit_sha="deadbeef",
                    status=JobStatus.CANCELLED,
                ),
            ])
            await session.commit()

            ctx = await IncrementalPipeline().execute(
                {"id": str(job_id)},
                repository_id=str(repo_id),
                db_session=session,
                branch="main",
            )
            assert ctx.data.get("cancelled") is True
        await engine.dispose()

    asyncio.run(_run())


def test_webhook_extracts_branch_and_embedding_task_disposes_engine():
    _load_worker_modules()
    webhook_tasks = importlib.import_module("app.workers.tasks.webhook_tasks")
    embedding_tasks = importlib.import_module("app.workers.tasks.embedding_tasks")

    assert webhook_tasks._extract_branch_from_ref("refs/heads/feature/auth") == "feature/auth"
    assert webhook_tasks._extract_branch_from_ref("refs/tags/v1.0") is None
    assert webhook_tasks._extract_branch_from_ref(None) is None

    disposed = False

    async def _fake_dispose():
        nonlocal disposed
        disposed = True

    fake_session = AsyncMock()
    fake_result = MagicMock()
    fake_result.scalars.return_value.all.return_value = []
    fake_session.execute = AsyncMock(return_value=fake_result)
    fake_session.commit = AsyncMock()
    fake_ctx = AsyncMock()
    fake_ctx.__aenter__ = AsyncMock(return_value=fake_session)
    fake_ctx.__aexit__ = AsyncMock(return_value=None)

    with (
        patch("app.infrastructure.postgres.session.AsyncSessionLocal", return_value=fake_ctx),
        patch("app.infrastructure.postgres.session.dispose_engine", new=_fake_dispose),
        patch.object(embedding_tasks, "EmbeddingStage") as mock_stage,
    ):
        mock_stage.return_value.execute = AsyncMock(return_value=SimpleNamespace(success=True))
        asyncio.run(embedding_tasks._generate_embeddings(str(uuid.uuid4())))

    assert disposed is True
