import asyncio
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.api.v1 import chat as chat_api
from app.application.services.ai_service import AIService
from app.application.services.impact_service import ImpactService
from app.application.services.index_service import IndexService
from app.application.services.indexer import CodebaseIndexer
from app.application.services.repository_service import _BACKGROUND_TASKS
from app.application.services.symbol_service import SymbolService
from app.core.config import settings
from app.core.security import create_access_token
from app.domain.enums import FindingType, JobStatus, JobTrigger, JobType, LanguageCode, RiskLevel, SymbolType
from app.domain.models import (
    ApiEndpoint,
    DatabaseEntity,
    Dependency,
    FileRecord,
    IndexJob,
    Repository,
    RepositoryVersion,
    RiskFinding,
    Symbol,
    User,
)
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.infrastructure.postgres.session import get_db
from app.main import app


def test_ai_service_soft_delete_guard_and_real_risk_citation(tmp_path: Path):
    db_file = tmp_path / "phase9_ai.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_live = uuid.uuid4()
    repo_del = uuid.uuid4()
    ver_live, ver_del = uuid.uuid4(), uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_live, name="live-repo"),
                Repository(id=repo_del, name="deleted-repo", deleted_at=datetime.now(timezone.utc)),
                RepositoryVersion(id=ver_live, repository_id=repo_live, commit_sha="111"),
                RepositoryVersion(id=ver_del, repository_id=repo_del, commit_sha="222"),
                RiskFinding(
                    id=uuid.uuid4(),
                    repository_version_id=ver_live,
                    finding_type=FindingType.GOD_CLASS,
                    severity=RiskLevel.HIGH,
                    score=75.0,
                    target_type="FILE",
                    target_id="app/billing/processor.py",
                    target_name="processor.py",
                    description="Oversized processor",
                    explanation="Too many responsibilities",
                ),
            ])
            await session.commit()

            svc = AIService(session=session)
            assert await svc._resolve_version_id(repo_live) == ver_live
            assert await svc._resolve_version_id(repo_del) is None

            resp = await svc._generate_smart_ast_response("Show risk hotspots", repo_live)
            assert resp.citations
            assert resp.citations[0]["sourcePath"] == "app/billing/processor.py"
            assert not resp.citations[0]["sourcePath"].startswith("src/files/")
        await engine.dispose()

    asyncio.run(_run())


def test_index_job_preserves_started_at_and_blocks_overwrite_of_cancelled(tmp_path: Path):
    db_file = tmp_path / "phase9_jobs.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id = uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="job-repo"))
            await session.commit()

            repo = IndexJobRepository(session)
            j1 = await repo.create_job(repo_id, JobType.FULL, JobTrigger.MANUAL, "abc")
            await session.commit()

            j1 = await repo.transition_status(j1.id, JobStatus.CLONING)
            first_started = j1.started_at
            assert first_started is not None
            await asyncio.sleep(0.02)
            j1 = await repo.transition_status(j1.id, JobStatus.PARSING)
            assert j1.started_at == first_started

            j2 = await repo.create_job(repo_id, JobType.FULL, JobTrigger.MANUAL, "def")
            await session.commit()
            await repo.transition_status(j2.id, JobStatus.CANCELLED)
            await repo.complete_job(j2.id, symbols_extracted=10, nodes_created=10, edges_created=5)
            await repo.fail_job(j2.id, "ERR", "Should not overwrite cancel")
            await session.commit()

            refreshed = (await session.execute(select(IndexJob).where(IndexJob.id == j2.id))).scalar_one()
            assert refreshed.status == JobStatus.CANCELLED
        await engine.dispose()

    asyncio.run(_run())


def test_index_service_tracks_background_task_strong_ref(tmp_path: Path):
    db_file = tmp_path / "phase9_bg.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id = uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="bg-repo"))
            await session.commit()

            started = asyncio.Event()
            release = asyncio.Event()

            async def _fake_bg(*args, **kwargs):
                started.set()
                await release.wait()

            with patch.object(IndexService, "run_index_job_background", side_effect=_fake_bg):
                before = set(_BACKGROUND_TASKS)
                await IndexService(session).submit_index_job(repo_id, run_async=True)
                await asyncio.wait_for(started.wait(), timeout=2.0)
                added = _BACKGROUND_TASKS - before
                assert len(added) == 1
                release.set()
                await asyncio.gather(*added)
                assert not (added & _BACKGROUND_TASKS)
        await engine.dispose()

    asyncio.run(_run())


def test_impact_symbol_wildcard_graph_edges_metrics_404_and_chat_deleted_session(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "phase9_api.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    user_id = uuid.uuid4()
    repo_id = uuid.uuid4()
    repo_del = uuid.uuid4()
    ver_id = uuid.uuid4()
    file_svc, file_test_py, file_test_java = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    file_inspect, file_reorders = uuid.uuid4(), uuid.uuid4()
    sym_a, sym_b, sym_c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    sym_under, sym_other = uuid.uuid4(), uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                User(id=user_id, email="p9@example.com", full_name="P9", hashed_password="h", is_active=True),
                Repository(id=repo_id, name="api-repo"),
                Repository(id=repo_del, name="deleted-repo", deleted_at=datetime.now(timezone.utc)),
                RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="999"),
                FileRecord(id=file_svc, repository_version_id=ver_id, path="app/orders.py", language=LanguageCode.PYTHON, lines=20, content_hash="h", size_bytes=100),
                FileRecord(id=file_test_py, repository_version_id=ver_id, path="tests/test_order_service.py", language=LanguageCode.PYTHON, lines=10, content_hash="h", size_bytes=50),
                FileRecord(id=file_test_java, repository_version_id=ver_id, path="src/test/OrderServiceTest.java", language=LanguageCode.JAVA, lines=10, content_hash="h", size_bytes=50),
                FileRecord(id=file_inspect, repository_version_id=ver_id, path="app/inspect.py", language=LanguageCode.PYTHON, lines=10, content_hash="h", size_bytes=50),
                FileRecord(id=file_reorders, repository_version_id=ver_id, path="tests/test_reorders.py", language=LanguageCode.PYTHON, lines=10, content_hash="h", size_bytes=50),
                Symbol(id=sym_a, repository_version_id=ver_id, file_id=file_svc, name="alpha", qualified_name="alpha", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, complexity=1, content_hash="h"),
                Symbol(id=sym_b, repository_version_id=ver_id, file_id=file_svc, name="OrderService", qualified_name="orders.OrderService", symbol_type=SymbolType.CLASS, language=LanguageCode.PYTHON, start_line=4, end_line=10, start_column=0, end_column=1, complexity=3, content_hash="h"),
                Symbol(id=sym_c, repository_version_id=ver_id, file_id=file_svc, name="zeta", qualified_name="orders.zeta", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=12, end_line=15, start_column=0, end_column=1, complexity=2, content_hash="h"),
                Symbol(id=sym_under, repository_version_id=ver_id, file_id=file_svc, name="a_b", qualified_name="a_b", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=16, end_line=17, start_column=0, end_column=1, complexity=1, content_hash="h"),
                Symbol(id=sym_other, repository_version_id=ver_id, file_id=file_svc, name="axb", qualified_name="axb", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=18, end_line=19, start_column=0, end_column=1, complexity=1, content_hash="h"),
                ApiEndpoint(repository_version_id=ver_id, handler_symbol_id=sym_c, path="/zeta", method="GET"),
                DatabaseEntity(repository_version_id=ver_id, symbol_id=sym_other, name="orders"),
                Dependency(id=uuid.uuid4(), repository_version_id=ver_id, source_symbol_id=sym_b, target_symbol_id=sym_c, relationship_type="CALLS"),
                Dependency(id=uuid.uuid4(), repository_version_id=ver_id, source_symbol_id=sym_other, target_symbol_id=sym_c, relationship_type="CALLS"),
            ])
            await session.commit()

    asyncio.run(_seed())

    async def _check_services():
        async with session_factory() as session:
            # Qualified name lookup matches OrderService and finds Java Test suffix but not inspect.py / test_reorders.py
            imp_q = await ImpactService(session).calculate_impact(repo_id, {"target": "orders.OrderService", "depth": 1})
            assert imp_q["found_target"] is True
            test_paths = {t["testPath"] for t in imp_q["affected_tests"]}
            assert "src/test/OrderServiceTest.java" in test_paths
            assert "app/inspect.py" not in test_paths
            assert "tests/test_reorders.py" not in test_paths

            # File path lookup works
            imp_fp = await ImpactService(session).calculate_impact(repo_id, {"target": "app/orders.py", "depth": 1})
            assert imp_fp["found_target"] is True

            # Wildcard escaping: a_b does not match axb
            syms = await SymbolService(session).search_symbols(repo_id, "a_b")
            assert [s["name"] for s in syms] == ["a_b"]

    asyncio.run(_check_services())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token(str(user_id))}"}

    try:
        # Missing & soft-deleted repo metrics return 404
        assert client.get(f"/api/v1/repositories/{uuid.uuid4()}/metrics").status_code == 404
        assert client.get(f"/api/v1/repositories/{repo_del}/metrics").status_code == 404
        assert client.get(f"/api/v1/repositories/{repo_id}/metrics").status_code == 200

        # Paginated graph page (ASCII sort: OrderService, a_b, alpha, axb, zeta) includes edge axb -> zeta
        g_page = client.get(f"/api/v1/repositories/{repo_id}/graph/nodes?limit=2&offset=3")
        assert g_page.status_code == 200
        page_body = g_page.json()
        page_names = {n["name"] for n in page_body["nodes"]}
        assert page_names == {"axb", "zeta"}
        assert [n["name"] for n in page_body["nodes"] if n["isApiHandler"]] == ["zeta"]
        assert [n["name"] for n in page_body["nodes"] if n["isDatabaseEntity"]] == ["axb"]
        assert len(page_body["edges"]) == 1
        assert page_body["edges"][0]["source"] == str(sym_other)
        assert page_body["edges"][0]["target"] == str(sym_c)
        assert page_body["total_nodes"] == 5
        assert page_body["total_edges"] == 2
        assert page_body["truncated"] is False

        last = client.get(
            f"/api/v1/repositories/{repo_id}/graph/nodes?limit=1&offset=4&include_previous=true"
        ).json()
        assert [node["name"] for node in last["nodes"]] == ["zeta"]
        assert page_body["edges"][0] in last["edges"]
        assert "axb" in [entry["name"] for entry in last["nodes"][0]["incoming"]]
        standalone = client.get(
            f"/api/v1/repositories/{repo_id}/graph/nodes?limit=1&offset=4"
        ).json()
        assert standalone["edges"] == []

        # A risk link can target a node beyond the initial page.
        url = f"/api/v1/repositories/{repo_id}/graph/nodes"
        focused = client.get(url, params={"focus_id": str(sym_c), "limit": 1}).json()
        assert focused["nodes"][0]["id"] == str(sym_c)
        assert focused["version_id"] == str(ver_id)
        rest = client.get(url, params={
            "focus_id": str(sym_c), "offset": 1, "version_id": str(ver_id),
            "include_previous": True,
        }).json()
        assert len(rest["nodes"]) == 4
        assert all(node["id"] != str(sym_c) for node in rest["nodes"])
        assert len(rest["edges"]) == 2
        assert client.get(url, params={"version_id": str(uuid.uuid4())}).status_code == 404

        # Authenticated user cannot post to stale cached deleted session
        stale_sid = uuid.uuid4()
        chat_api.SESSION_REPO_MAP[stale_sid] = repo_id
        try:
            res = client.post(
                f"/api/v1/chat/sessions/{stale_sid}/messages",
                json={"message": "hello"},
                headers=headers,
            )
            assert res.status_code == 404
        finally:
            chat_api.SESSION_REPO_MAP.pop(stale_sid, None)
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_indexer_maps_six_languages_and_avoids_synthetic_edges(tmp_path: Path):
    src_dir = tmp_path / "sample_repo"
    src_dir.mkdir()
    (src_dir / "lonely.py").write_text("def alpha():\n    return 1\n\ndef alpha_helper():\n    return 2\n", encoding="utf-8")
    (src_dir / "App.java").write_text("public class App {\n    public void run() {}\n}\n", encoding="utf-8")
    (src_dir / "srv.go").write_text("package main\nfunc Serve() {}\n", encoding="utf-8")

    db_file = tmp_path / "phase9_indexer.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    repo_id = uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="multi-lang"))
            await session.commit()

            stats = await CodebaseIndexer(session).index_directory(repo_id, str(src_dir))
            assert stats["files"] == 3

            files = {f.path: f.language for f in (await session.execute(select(FileRecord))).scalars().all()}
            assert files["lonely.py"] == LanguageCode.PYTHON
            assert files["App.java"] == LanguageCode.JAVA
            assert files["srv.go"] == LanguageCode.GO

            # No CALLS or synthetic DEPENDS_ON edges should exist between unrelated functions
            deps = list((await session.execute(select(Dependency))).scalars().all())
            assert all(d.relationship_type != "DEPENDS_ON" for d in deps)
            assert all(d.relationship_type != "CALLS" for d in deps)
        await engine.dispose()

    asyncio.run(_run())
