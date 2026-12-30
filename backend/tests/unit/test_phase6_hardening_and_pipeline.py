import asyncio
import hashlib
import importlib
import socket
import sys
import types
import uuid
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import networkx as nx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1.ws import ConnectionManager
from app.core.config import settings
from app.core.dependencies import get_current_user, require_role
from app.core.exceptions import AnalysisError, ArchiveSecurityError, AuthenticationError, AuthorizationError, SSRFProtectionError
from app.core.security import create_access_token, create_refresh_token, hash_password, validate_archive_member, validate_repository_url
from app.domain.enums import JobStatus, MemberRole, SourceType, SymbolType
from app.domain.models import ApiKey, ChatSession, Dependency, IndexJob, Membership, Organization, Repository, RepositorySource, RepositoryVersion, RiskFinding, Symbol, User
from app.infrastructure.filesystem.archive import SecureArchiveExtractor
from app.infrastructure.git.clone_manager import CloneManager
from app.infrastructure.neo4j.graph_repository import GraphRepository
from app.infrastructure.neo4j.queries.risk_queries import RiskQueries
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.middleware.rate_limit_middleware import parse_rate_limit
from app.workers.pipelines.incremental import IncrementalPipeline
from app.workers.pipelines.index_pipeline import IndexPipeline
from app.workers.pipelines.stages.base_stage import PipelineContext, StageResult
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage


def _load_worker_modules():
    """Import celery worker and webhook_tasks, stubbing celery only if absent locally."""
    injected = False
    if "celery" not in sys.modules:
        try:
            importlib.import_module("celery")
        except ModuleNotFoundError:
            fake_celery_mod = types.ModuleType("celery")

            class _FakeConf(dict):
                def __getattr__(self, key):
                    return self[key]

            class _FakeControl:
                def revoke(self, *args, **kwargs):
                    return None

            class _FakeCelery:
                def __init__(self, *args, **kwargs):
                    self.conf = _FakeConf()
                    self.control = _FakeControl()

                def task(self, *args, **kwargs):
                    def _decorator(fn):
                        return fn
                    return _decorator

            fake_celery_mod.Celery = _FakeCelery  # type: ignore[attr-defined]
            sys.modules["celery"] = fake_celery_mod
            injected = True
    try:
        worker_mod = importlib.import_module("app.workers.worker")
        webhook_mod = importlib.import_module("app.workers.tasks.webhook_tasks")
        return worker_mod.celery_app, webhook_mod._extract_candidate_urls, webhook_mod._run_webhook_incremental, injected
    finally:
        pass


def _make_fake_neo4j_driver(captured: list[tuple[str, dict]], rows: list[dict] | None = None):
    async def _run(query, params=None):
        captured.append((query, params or {}))
        result = MagicMock()

        async def _gen():
            for row in (rows or []):
                yield row

        result.__aiter__ = lambda self=None: _gen()
        result.single = AsyncMock(return_value={"created": 1})
        return result

    sess = MagicMock()
    sess.run = AsyncMock(side_effect=_run)
    sess.__aenter__ = AsyncMock(return_value=sess)
    sess.__aexit__ = AsyncMock(return_value=None)
    drv = MagicMock()
    drv.session.return_value = sess
    return drv


def test_risk_queries_use_neo4j5_count_subquery():
    captured: list[tuple[str, dict]] = []
    driver = _make_fake_neo4j_driver(captured, rows=[])
    rq = RiskQueries(driver)
    asyncio.run(rq.get_high_degree_nodes("ver-1", min_degree=5))
    cypher, params = captured[0]
    assert "size([" not in cypher
    assert "COUNT { (n)<-[]-() }" in cypher
    assert "COUNT { (n)-[]->() }" in cypher
    assert params["version_id"] == "ver-1"


def test_graph_repository_rejects_invalid_db_access_type_and_skips_null_labels():
    captured: list[tuple[str, dict]] = []
    driver = _make_fake_neo4j_driver(
        captured,
        rows=[{"label": None, "count": 2}, {"label": "Symbol", "count": 5}],
    )
    repo = GraphRepository(driver)
    with pytest.raises(ValueError, match="Unsupported database access_type"):
        asyncio.run(repo.create_db_entity({"id": "db1"}, ["s1"], "DROP TABLE"))
    stats = asyncio.run(repo.get_graph_stats("ver-1"))
    assert stats == {"Symbol": 5}


def test_graph_build_persists_imports_and_syncs_db_events_and_complexity(tmp_path: Path):
    db_file = tmp_path / "phase6_graph.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    captured: list[tuple[str, dict]] = []
    neo4j_drv = _make_fake_neo4j_driver(captured)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            repo_id = uuid.uuid4()
            ver_id = uuid.uuid4()
            session.add(Repository(id=repo_id, name="g-repo"))
            session.add(RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="abc"))
            await session.flush()

            s1 = uuid.uuid4()
            s2 = uuid.uuid4()
            ctx = PipelineContext(
                job_id="job-1",
                repository_version_id=str(ver_id),
                data={
                    "repository_id": str(repo_id),
                    "db_session": session,
                    "neo4j_driver": neo4j_drv,
                    "files": ["app/api.py", "app/service.py"],
                    "symbols": [
                        {
                            "id": s1, "name": "handle_order", "qualified_name": "handle_order",
                            "symbol_type": SymbolType.FUNCTION, "file_path": "app/api.py",
                            "start_line": 1, "end_line": 25, "complexity": 24,
                        },
                        {
                            "id": s2, "name": "process_order", "qualified_name": "process_order",
                            "symbol_type": SymbolType.FUNCTION, "file_path": "app/service.py",
                            "start_line": 1, "end_line": 10, "complexity": 9,
                        },
                    ],
                    "calls": [],
                    "imports": [{"source_file": "app/api.py", "module": "app.service", "names": ["process_order"]}],
                    "apis": [],
                    "database": [SimpleNamespace(table_name="orders", name="process_order", file_path="app/service.py", access_type="write")],
                    "events": [
                        {"channel": "order.created", "file_path": "app/service.py", "line_number": 5, "pattern": "bus.publish"},
                        {"channel": "order.created", "file_path": "app/api.py", "line_number": 3, "pattern": "bus.subscribe"},
                    ],
                },
            )
            res = await GraphBuildStage().execute(ctx)
            await session.commit()
            deps = list((await session.execute(select(Dependency).where(Dependency.repository_version_id == ver_id))).scalars().all())
            return res, deps, ctx.data["edges_created"]

    try:
        res, deps, edges_created = asyncio.run(_run())
        assert res.success
        assert edges_created == 1
        assert len(deps) == 1 and deps[0].relationship_type == "IMPORTS"
        queries_text = "\n".join(q for q, _ in captured)
        assert "MERGE (source)-[r:IMPORTS]->(target)" in queries_text
        assert "WRITES_TO" in queries_text
        assert "PUBLISHES" in queries_text
        assert "SUBSCRIBED_BY" in queries_text
        sym_params = next(p for q, p in captured if "MERGE (sym:Symbol" in q)
        assert sym_params["symbols"][0]["props"]["complexity"] == 24
        assert sym_params["symbols"][0]["props"]["symbol_type"] == "function"
    finally:
        asyncio.run(engine.dispose())


def test_risk_analysis_uses_centrality_keeps_all_findings_and_graph_node_id(tmp_path: Path):
    db_file = tmp_path / "phase6_risk.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            repo_id = uuid.uuid4()
            ver_id = uuid.uuid4()
            session.add(Repository(id=repo_id, name="risk-repo"))
            session.add(RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="abc"))
            await session.flush()

            s1, s2, s3 = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
            g = nx.DiGraph()
            g.add_edge(str(s1), str(s2))
            g.add_edge(str(s2), str(s3))
            ctx = PipelineContext(
                job_id="risk-job",
                repository_version_id=str(ver_id),
                data={
                    "db_session": session,
                    "graph": g,
                    "files": ["core.py"],
                    "git_churn": {"core.py": SimpleNamespace(commit_count=50)},
                    "symbols": [
                        {"id": s1, "name": "entry", "file_path": "core.py", "complexity": 1},
                        {"id": s2, "name": "hub", "file_path": "core.py", "complexity": 50},
                        {"id": s3, "name": "leaf", "file_path": "core.py", "complexity": 1},
                    ],
                },
            )
            res = await RiskAnalysisStage().execute(ctx)
            await session.commit()
            rows = list((await session.execute(select(RiskFinding).where(RiskFinding.repository_version_id == ver_id))).scalars().all())
            return res, rows, str(s2)

    try:
        res, rows, hub_id = asyncio.run(_run())
        assert res.success
        hub_findings = [r for r in rows if r.graph_node_id == hub_id]
        assert len(hub_findings) >= 2  # complexity + churn + coverage findings all persisted
        assert any((r.evidence or {}).get("centrality", 0) > 0 for r in hub_findings)
    finally:
        asyncio.run(engine.dispose())


def test_index_pipeline_cleans_cloned_workspace_on_failure(tmp_path: Path):
    cloned = tmp_path / "outer" / "repo"
    cloned.mkdir(parents=True)
    (cloned / "a.py").write_text("x = 1\n", encoding="utf-8")

    class _PopulateCloneStage:
        name = "FakeClone"
        async def execute(self, ctx: PipelineContext):
            ctx.data["cloned_path"] = cloned
            ctx.data["cleanup_workspace"] = True
            return StageResult(success=True, message="cloned")

    class _FailStage:
        name = "Boom"
        async def execute(self, ctx: PipelineContext):
            return StageResult(success=False, message="boom")

    pipeline = IndexPipeline()
    pipeline.stages = [_PopulateCloneStage(), _FailStage()]
    with patch("app.workers.pipelines.index_pipeline.JobStateMachine.transition", new=AsyncMock()), patch(
        "app.infrastructure.git.clone_manager.clone_manager.workspace_root", str(tmp_path)
    ):
        asyncio.run(pipeline.execute(job_id="cleanup-test"))
    assert not cloned.exists()


def test_celery_defaults_and_incremental_pipeline_stages():
    celery_app, _, _, _ = _load_worker_modules()
    assert celery_app.conf.task_acks_late is True
    assert celery_app.conf.worker_prefetch_multiplier == 1
    assert celery_app.conf.task_soft_time_limit == 600
    assert celery_app.conf.task_time_limit == 660
    assert celery_app.conf.task_reject_on_worker_lost is True
    stage_names = [s.__class__.__name__ for s in IncrementalPipeline().stages]
    for expected in ("FetchStage", "CloneStage", "ImportAnalysisStage", "ApiAnalysisStage", "DatabaseAnalysisStage", "EventAnalysisStage"):
        assert expected in stage_names


def test_webhook_url_matching_and_incremental_execution(tmp_path: Path):
    _, extract_candidate_urls, run_webhook_incremental, _ = _load_worker_modules()
    urls = extract_candidate_urls({"repository": {"html_url": "https://github.com/org/repo"}})
    assert "https://github.com/org/repo" in urls
    assert "https://github.com/org/repo.git" in urls

    db_file = tmp_path / "phase6_webhook.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        repo_id = uuid.uuid4()
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="wh-repo"))
            session.add(RepositorySource(id=uuid.uuid4(), repository_id=repo_id, source_type=SourceType.GITHUB, source_url="https://github.com/org/repo.git"))
            await session.commit()

        class _FakeSessionCM:
            async def __aenter__(self):
                self._s = session_factory()
                return await self._s.__aenter__()
            async def __aexit__(self, *args):
                return await self._s.__aexit__(*args)

        with (
            patch("app.infrastructure.postgres.session.AsyncSessionLocal", _FakeSessionCM),
            patch("app.infrastructure.postgres.session.dispose_engine", new=AsyncMock()),
            patch("app.infrastructure.neo4j.driver.get_driver", new=AsyncMock(side_effect=RuntimeError("no neo4j"))),
            patch.object(IncrementalPipeline, "execute", new=AsyncMock()) as mock_exec,
        ):
            repo = {"html_url": "https://github.com/org/repo", "default_branch": "main"}
            for event in [
                {"ref": "refs/tags/v1"},
                {"ref": "refs/heads/main", "deleted": True},
                {"ref": "refs/heads/feature"},
            ]:
                assert not await run_webhook_incremental({"repository": repo, **event})
            handled = await run_webhook_incremental(
                {"repository": {"html_url": "https://github.com/org/repo"}, "after": "1234567890", "before": "0000000"}
            )
            assert handled is True
            assert mock_exec.await_count == 1
            _, kwargs = mock_exec.call_args
            assert kwargs["repository_id"] == str(repo_id)

        async with session_factory() as session:
            jobs = list((await session.execute(select(IndexJob))).scalars().all())
            assert len(jobs) == 1
            assert jobs[0].trigger.value == "webhook"
            assert jobs[0].job_type.value == "incremental"

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_ssrf_blocks_ipv4_mapped_and_ipv6_loopback():
    with patch("app.core.security.socket.getaddrinfo", return_value=[(socket.AF_INET6, 0, 0, "", ("::ffff:127.0.0.1", 443, 0, 0))]):
        with pytest.raises(SSRFProtectionError):
            validate_repository_url("https://evil.example/repo.git")
    with patch("app.core.security.socket.getaddrinfo", return_value=[(socket.AF_INET6, 0, 0, "", ("::1", 443, 0, 0))]):
        with pytest.raises(SSRFProtectionError):
            validate_repository_url("https://evil.example/repo.git")


def test_archive_validation_and_streaming_size_limit(tmp_path: Path):
    with pytest.raises(ArchiveSecurityError):
        validate_archive_member("C:\\Windows\\system32\\cmd.exe", str(tmp_path))
    with pytest.raises(ArchiveSecurityError):
        validate_archive_member("src/bad\x00.py", str(tmp_path))

    zip_path = tmp_path / "test.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("src/ok.py", "print('ok')\n")
    dest = tmp_path / "out"
    SecureArchiveExtractor().extract_zip(zip_path, dest)
    assert (dest / "src" / "ok.py").read_text(encoding="utf-8") == "print('ok')\n"

    # Spoofed/oversized file enforcement during streaming read
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("big.py", "a" * 2048)
    with patch("app.infrastructure.filesystem.archive.MAX_FILE_SIZE", 1024):
        with pytest.raises(ArchiveSecurityError):
            SecureArchiveExtractor().extract_zip(zip_path, tmp_path / "out2")


def test_clone_manager_blocks_option_injection(tmp_path: Path):
    cm = CloneManager(workspace_root=str(tmp_path))
    with patch("app.infrastructure.git.clone_manager.validate_repository_url", return_value="https://github.com/org/repo.git"):
        with pytest.raises(AnalysisError, match="Invalid branch name"):
            asyncio.run(cm.shallow_clone("https://github.com/org/repo.git", branch="--upload-pack=evil"))
    with pytest.raises(AnalysisError, match="Invalid since_sha"):
        asyncio.run(cm.fetch_incremental(tmp_path, "--upload-pack=evil"))


def test_auth_inactive_user_and_password_policy(tmp_path: Path):
    db_file = tmp_path / "phase6_auth.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(
                User(
                    id=uuid.uuid4(),
                    email="inactive@example.com",
                    full_name="Inactive",
                    hashed_password=hash_password("ValidPass123!"),
                    is_active=False,
                )
            )
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    try:
        assert client.post("/api/v1/auth/register", json={"email": "s@example.com", "password": "123", "full_name": "S"}).status_code == 422
        assert client.post("/api/v1/auth/login", json={"email": "inactive@example.com", "password": "ValidPass123!"}).status_code == 403
        # Fetch inactive user id for refresh token
        async def _get_uid():
            async with session_factory() as session:
                return (await session.execute(select(User.id))).scalar_one()
        uid = asyncio.run(_get_uid())
        refresh = create_refresh_token(str(uid))
        assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh}).status_code == 403
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_api_key_auth_bearer_edge_case_and_require_role(tmp_path: Path):
    db_file = tmp_path / "phase6_deps.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    uid = uuid.uuid4()
    org_id = uuid.uuid4()
    raw_valid = "rg_valid_test_key_123456"
    raw_expired = "rg_expired_test_key_123456"

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            user = User(id=uid, email="k@example.com", full_name="K", hashed_password="h", is_active=True)
            org = Organization(id=org_id, name="Org", slug="org")
            session.add_all([user, org])
            await session.flush()
            session.add(Membership(id=uuid.uuid4(), user_id=uid, organization_id=org_id, role=MemberRole.VIEWER))
            session.add(ApiKey(id=uuid.uuid4(), user_id=uid, name="Valid", key_hash=hashlib.sha256(raw_valid.encode()).hexdigest()))
            session.add(
                ApiKey(
                    id=uuid.uuid4(),
                    user_id=uid,
                    name="Expired",
                    key_hash=hashlib.sha256(raw_expired.encode()).hexdigest(),
                    expires_at=datetime.now(timezone.utc) - timedelta(hours=1),
                )
            )
            await session.commit()

            authed = await get_current_user(authorization=None, x_api_key=raw_valid, db=session)
            assert authed.id == uid
            authed2 = await get_current_user(authorization=f"Bearer {raw_valid}", x_api_key=None, db=session)
            assert authed2.id == uid
            with pytest.raises(AuthenticationError):
                await get_current_user(authorization=None, x_api_key=raw_expired, db=session)
            with pytest.raises(AuthenticationError):
                await get_current_user(authorization="Bearer ", x_api_key=None, db=session)

            checker = require_role("owner", "admin")
            with pytest.raises(AuthorizationError):
                await checker(organization_id=org_id, current_user=authed, db=session)
            viewer_checker = require_role("viewer")
            assert (await viewer_checker(organization_id=org_id, current_user=authed, db=session)).id == uid

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_rate_limit_parser_and_chat_cross_repo_guard(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    assert parse_rate_limit("10/minute") == (10, 60)
    assert parse_rate_limit("30/hour") == (30, 3600)
    assert parse_rate_limit("bad") == (200, 60)

    db_file = tmp_path / "phase6_chat.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    repo_a, repo_b, sid = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    uid = uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                User(id=uid, email="c@example.com", full_name="C", hashed_password="h", is_active=True),
                Repository(id=repo_a, name="a"),
                Repository(id=repo_b, name="b"),
                ChatSession(id=sid, user_id=uid, title=f"repogenome_repo_id:{repo_a}|Chat"),
            ])
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    try:
        resp = client.post(
            f"/api/v1/chat/sessions/{sid}/messages",
            json={"message": "hello", "repository_id": str(repo_b)},
            headers={"Authorization": f"Bearer {create_access_token(str(uid))}"},
        )
        assert resp.status_code == 400
        assert client.post(f"/api/v1/chat/sessions/{sid}/messages", json={"message": ""}).status_code == 422
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_graph_pagination_metadata_and_job_cancel_broadcast(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "phase6_graph_api.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    repo_id = uuid.uuid4()
    ver_id = uuid.uuid4()
    job_id = uuid.uuid4()

    async def _seed():
        from app.domain.enums import JobTrigger, JobType, LanguageCode
        from app.domain.models import FileRecord

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="pag-repo"))
            session.add(RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="abc"))
            session.add(IndexJob(id=job_id, repository_id=repo_id, job_type=JobType.FULL, status=JobStatus.QUEUED, trigger=JobTrigger.MANUAL, celery_task_id="task-123"))
            await session.flush()
            fid = uuid.uuid4()
            session.add(FileRecord(id=fid, repository_version_id=ver_id, path="m.py", language=LanguageCode.PYTHON, lines=10, content_hash="h", size_bytes=50))
            await session.flush()
            for idx in range(3):
                session.add(
                    Symbol(
                        id=uuid.uuid4(), repository_version_id=ver_id, file_id=fid,
                        name=f"fn_{idx}", qualified_name=f"fn_{idx}", symbol_type=SymbolType.FUNCTION,
                        language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, content_hash="h",
                    )
                )
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    try:
        r = client.get(f"/api/v1/repositories/{repo_id}/graph/nodes?limit=2&offset=0")
        assert r.status_code == 200
        body = r.json()
        assert len(body["nodes"]) == 2
        assert body["total_nodes"] == 3
        assert body["truncated"] is True

        celery_app, _, _, _ = _load_worker_modules()
        with patch.object(celery_app.control, "revoke") as mock_revoke:
            cancel_res = client.post(f"/api/v1/jobs/{job_id}/cancel")
            assert cancel_res.status_code == 200
            assert cancel_res.json()["status"] == "cancelled"
            mock_revoke.assert_called_once_with("task-123", terminate=True)
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_ws_local_event_tracking_and_rate_limit_health_bypass():
    mgr = ConnectionManager()
    assert mgr.is_local_event("evt-1") is False
    asyncio.run(mgr.broadcast_live({"event_id": "evt-1", "type": "job_progress"}))
    assert mgr.is_local_event("evt-1") is True
    assert mgr.is_local_event("evt-2") is False

    fake_redis = MagicMock()
    fake_redis.incr = AsyncMock(return_value=1)
    fake_redis.expire = AsyncMock(return_value=True)
    fake_redis.ttl = AsyncMock(return_value=60)
    client = TestClient(app)
    with patch("app.infrastructure.redis.client.get_redis_client", return_value=fake_redis):
        assert client.get("/health").status_code == 200
        assert client.get("/api/v1/health/live").status_code == 200
        assert client.get("/metrics").status_code == 200
        assert fake_redis.incr.await_count == 0

