"""Boundaries for synthetic workspaces, disposable accounts and mocked workers."""
import uuid
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest
from pydantic import ValidationError

from app.core.config import settings
from app.core.dependencies import require_auth_in_production
from app.core.exceptions import ArchiveSecurityError, AuthenticationError
from app.core.security import verify_password
from app.infrastructure.filesystem.archive import extractor
from app.schemas.repository import RepositoryCreate
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.normalize import NormalizeStage


@pytest.mark.parametrize("record", [
    "pbkdf2_sha256$bad$no", "pbkdf2_sha256$0123$non-ascii-\u2665", "pbkdf2_sha256$$",
])
def test_corrupt_password_record_fails_closed(record: str) -> None:
    assert not verify_password("sample", record)


@pytest.mark.parametrize("path", [
    ".git/config", "nested/.GiT/HEAD", "src/CON.txt", "pkg/name:alt.py",
    "a/" * 65 + "main.py", "test./app.ts", "dir//empty.js", "space /x.c",
])
def test_archive_portable_names_only(path: str, tmp_path: Path) -> None:
    archive = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(path, "example")
    with pytest.raises(ArchiveSecurityError):
        extractor.extract_zip(archive, tmp_path / "out")


def test_archive_preserves_preexisting_file(tmp_path: Path) -> None:
    archive = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("main.py", "new")
    (tmp_path / "main.py").write_text("original")
    with pytest.raises(ArchiveSecurityError):
        extractor.extract_zip(archive, tmp_path)
    assert (tmp_path / "main.py").read_text() == "original"


def test_case_collision_preflight_writes_nothing(tmp_path: Path) -> None:
    archive = tmp_path / "fixture.zip"
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr("api/Main.java", "first")
        bundle.writestr("API/main.java", "second")
    with pytest.raises(ArchiveSecurityError):
        extractor.extract_zip(archive, tmp_path / "out")
    assert not list((tmp_path / "out").rglob("*.java"))


@pytest.mark.parametrize("url", [
    "git://example.org/team/demo", "https://example.org/a?x=1", "https://example.org/a#part",
    "https://example.org:8443/project", "https://example.org/user/repo\nmore",
])
def test_remote_transport_contract(url: str) -> None:
    with pytest.raises(ValidationError):
        RepositoryCreate(name="demo", source_url=url)


async def test_staging_requires_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "staging")
    with pytest.raises(AuthenticationError):
        await require_auth_in_production(None, None, AsyncMock())


async def test_binary_source_is_excluded(tmp_path: Path) -> None:
    (tmp_path / "binary.py").write_bytes(b"hello\x00binary")
    (tmp_path / "ok.py").write_text("print(42)")
    ctx = PipelineContext("unit", workspace_path=str(tmp_path))
    assert (await NormalizeStage().execute(ctx)).success
    assert ctx.data["files"] == ["ok.py"]


async def test_total_source_budget(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings.workers, "max_repo_size_mb", 1)
    for name in ("one.py", "two.py"):
        (tmp_path / name).write_bytes(b"a" * 600000)
    ctx = PipelineContext("unit", workspace_path=str(tmp_path))
    assert not (await NormalizeStage().execute(ctx)).success
    assert not ctx.data.get("files")


async def test_webhook_cannot_choose_workspace(tmp_path: Path) -> None:
    from app.workers.pipelines.incremental import IncrementalPipeline

    pipeline = IncrementalPipeline()
    pipeline.state_machine.transition = AsyncMock()
    pipeline.stages = []
    ctx = await pipeline.execute({"id": "job", "workspace_path": str(tmp_path)})
    assert ctx.workspace_path is None


@pytest.mark.parametrize("matches", [True, False])
async def test_checkout_identifies_actual_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, matches: bool
) -> None:
    from app.workers.pipelines.stages.clone import CloneStage, clone_manager

    signed = "a" * 40
    actual = signed if matches else "b" * 40
    monkeypatch.setattr(clone_manager, "shallow_clone", AsyncMock(return_value=tmp_path))
    monkeypatch.setattr(clone_manager, "head_sha", AsyncMock(return_value=actual), raising=False)
    session = AsyncMock()
    job, version = Mock(), Mock()
    session.get.side_effect = [job, version]
    ctx = PipelineContext(str(uuid.uuid4()), str(uuid.uuid4()), data={
        "source_url": "https://example.org/team/demo", "db_session": session,
        "webhook_payload": {"after": signed},
    })
    result = await CloneStage().execute(ctx)
    assert result.success is matches
    assert ctx.data["cleanup_workspace"]
    if matches:
        assert job.commit_sha == version.commit_sha == actual
    else:
        session.get.assert_not_awaited()


def test_nested_settings_read_dotenv(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import Settings
    monkeypatch.chdir(tmp_path)
    for key in ("DATABASE_URL", "DB_URL", "REDIS_URL", "OTEL_ENABLED", "JWT_SECRET_KEY"):
        monkeypatch.delenv(key, raising=False)
    (tmp_path / ".env").write_text(
        "DATABASE_URL=sqlite+aiosqlite:///./fixture.db\n"
        "REDIS_URL=redis://example.invalid:6379/1\n"
        "OTEL_ENABLED=false\nJWT_SECRET_KEY=synthetic-fixture\n"
    )
    config = Settings()
    assert config.database.url.endswith("fixture.db")
    assert config.redis.url == "redis://example.invalid:6379/1"
    assert not config.otel.enabled
    assert config.security.jwt_secret_key == "synthetic-fixture"
    monkeypatch.setenv("DATABASE_URL", "sqlite+aiosqlite:///./override.db")
    assert Settings().database.url.endswith("override.db")


def test_batch_churn_uses_history_and_tracks_renames(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.infrastructure.git.analyzer import GitAnalyzer
    analyzer = object.__new__(GitAnalyzer)
    analyzer.repo = Mock()
    analyzer.repo.git.log.return_value = (
        b"\x00a@example.invalid\x00fix: edit\n\x00\nM\x00new.py\x00"
        b"\x00b@example.invalid\x00rename\n\x00\nR100\x00old.py\x00new.py\x00"
        b"\x00b@example.invalid\x00create\n\x00\nA\x00old.py\x00"
    )
    result = analyzer.summarize_churn()
    assert list(result) == ["new.py"]
    assert result["new.py"].commit_count == 3
    assert result["new.py"].author_count == 2
    assert result["new.py"].bug_fix_commit_count == 1
    analyzer.repo.git.log.assert_called_once()
