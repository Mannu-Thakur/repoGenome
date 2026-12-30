import asyncio
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.services.pipeline_runner import run_index_pipeline_for_job
from app.application.services.repository_service import RepositoryService
from app.core.config import settings
from app.core.security import create_access_token
from app.domain.enums import JobStatus, JobTrigger, JobType, LanguageCode, MemberRole, SymbolType
from app.domain.models import (
    FileRecord,
    IndexJob,
    Membership,
    Organization,
    Project,
    Repository,
    RepositoryVersion,
    Symbol,
    User,
)
from app.infrastructure.neo4j import driver as neo4j_driver_mod
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.workers.pipelines.index_pipeline import IndexPipeline
from app.workers.pipelines.stages.base_stage import PipelineContext, StageResult
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage
from app.workers.pipelines.stages.symbol_extraction import SymbolExtractionStage
from app.workers.pipelines.state_machine import JobStateMachine


def test_neo4j_get_driver_cleans_up_failed_connection(monkeypatch: pytest.MonkeyPatch):
    fake_driver = MagicMock()
    fake_driver.verify_connectivity = AsyncMock(side_effect=RuntimeError("boom"))
    fake_driver.close = AsyncMock()
    fake_factory = MagicMock()
    fake_factory.driver.return_value = fake_driver

    monkeypatch.setattr(neo4j_driver_mod, "_driver", None)
    monkeypatch.setattr(neo4j_driver_mod, "AsyncGraphDatabase", fake_factory)

    async def _run():
        with pytest.raises(RuntimeError, match="boom"):
            await neo4j_driver_mod.get_driver()

    asyncio.run(_run())
    assert neo4j_driver_mod._driver is None
    fake_driver.close.assert_awaited_once()


def test_pipeline_stops_when_cancelled_and_state_machine_preserves_cancelled(tmp_path: Path):
    db_file = tmp_path / "phase10_cancel.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id = uuid.uuid4()
    job_id = uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_id, name="cancel-repo"),
                IndexJob(
                    id=job_id,
                    repository_id=repo_id,
                    job_type=JobType.FULL,
                    trigger=JobTrigger.MANUAL,
                    commit_sha="abc",
                    status=JobStatus.CANCELLED,
                ),
            ])
            await session.commit()

            ctx = await IndexPipeline().execute(
                job_id=str(job_id),
                repository_id=str(repo_id),
                db_session=session,
            )
            assert ctx.data.get("cancelled") is True

            await JobStateMachine().transition(
                str(job_id),
                "COMPLETED",
                progress=100,
                message="Should stay cancelled",
                db_session=session,
                repository_id=str(repo_id),
            )
            refreshed = (await session.execute(select(IndexJob).where(IndexJob.id == job_id))).scalar_one()
            assert refreshed.status == JobStatus.CANCELLED
        await engine.dispose()

    asyncio.run(_run())


def test_symbol_extraction_persists_signature_and_risk_stage_uses_real_test_paths(tmp_path: Path):
    db_file = tmp_path / "phase10_stages.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_id = uuid.uuid4()
    ver_id = uuid.uuid4()
    sym_obj = SimpleNamespace(
        name="process_order",
        symbol_type=SymbolType.FUNCTION,
        parent_name=None,
        location=SimpleNamespace(start_point=(0, 0), end_point=(4, 0)),
        signature="def process_order(order_id: str) -> bool:",
    )

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_id, name="sig-repo"),
                RepositoryVersion(id=ver_id, repository_id=repo_id, commit_sha="sig1"),
            ])
            await session.commit()

            ctx = PipelineContext(
                job_id="sig-job",
                repository_version_id=str(ver_id),
                data={
                    "db_session": session,
                    "ast": {"app/inspect.py": SimpleNamespace(symbols=[sym_obj])},
                    "file_sources": {"app/inspect.py": "def process_order(order_id: str) -> bool:\n    return True\n"},
                    "file_hashes": {"app/inspect.py": "hash1"},
                    "languages": {"app/inspect.py": "python"},
                    "files": ["app/inspect.py"],
                },
            )
            res = await SymbolExtractionStage().execute(ctx)
            assert res.success
            db_sym = (await session.execute(select(Symbol))).scalar_one()
            assert db_sym.signature == "def process_order(order_id: str) -> bool:"

            risk_res = await RiskAnalysisStage().execute(ctx)
            assert risk_res.success
            for finding in ctx.data["risks"]:
                # app/inspect.py must NOT be misclassified as a test file raising coverage to 0.8
                assert finding["evidence"].get("test_coverage") != 0.8
        await engine.dispose()

    asyncio.run(_run())


def test_pipeline_runner_creates_fresh_versions_and_metrics_use_latest_version(tmp_path: Path):
    workspace = tmp_path / "repo_ws"
    workspace.mkdir()
    (workspace / "service.py").write_text("def handle_req():\n    return 1\n", encoding="utf-8")

    db_file = tmp_path / "phase10_runner.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    repo_id = uuid.uuid4()

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(Repository(id=repo_id, name="runner-repo"))
            job1 = IndexJob(
                id=uuid.uuid4(),
                repository_id=repo_id,
                job_type=JobType.FULL,
                trigger=JobTrigger.MANUAL,
                commit_sha="v1",
                status=JobStatus.QUEUED,
            )
            job2 = IndexJob(
                id=uuid.uuid4(),
                repository_id=repo_id,
                job_type=JobType.FULL,
                trigger=JobTrigger.MANUAL,
                commit_sha="v2",
                status=JobStatus.QUEUED,
            )
            session.add_all([job1, job2])
            await session.commit()

        with patch(
            "app.application.services.pipeline_runner._try_get_neo4j_driver",
            new=AsyncMock(return_value=None),
        ):
            v1 = await run_index_pipeline_for_job(
                job1.id, repo_id, workspace_path=str(workspace), branch="v1", session_factory=session_factory
            )
            await asyncio.sleep(0.02)
            v2 = await run_index_pipeline_for_job(
                job2.id, repo_id, workspace_path=str(workspace), branch="v2", session_factory=session_factory
            )
        assert v1 is not None and v2 is not None and v1 != v2

        async with session_factory() as session:
            metrics = await RepositoryService(session).get_repository_metrics(repo_id)
            assert metrics["files"] == 1
            assert metrics["symbols"] == 1
            j2 = (await session.execute(select(IndexJob).where(IndexJob.id == job2.id))).scalar_one()
            assert j2.status == JobStatus.COMPLETED
            assert j2.started_at is not None
            assert j2.files_total == j2.files_processed == 1
            assert metrics["last_indexed_at"].endswith("+00:00")
            failed_job = IndexJob(
                id=uuid.uuid4(), repository_id=repo_id, job_type=JobType.FULL,
                trigger=JobTrigger.MANUAL, commit_sha="v3", status=JobStatus.QUEUED,
            )
            session.add(failed_job)
            await session.commit()
            with patch(
                "app.application.services.pipeline_runner._try_get_neo4j_driver",
                new=AsyncMock(return_value=None),
            ):
                failed = await run_index_pipeline_for_job(
                    failed_job.id, repo_id, session_factory=session_factory
                )
            assert failed is None
            await session.refresh(failed_job)
            assert failed_job.status == JobStatus.FAILED

            # Fail after symbol rows have already been committed by progress updates.
            late_job = IndexJob(
                id=uuid.uuid4(), repository_id=repo_id, job_type=JobType.FULL,
                trigger=JobTrigger.MANUAL, commit_sha="v4", status=JobStatus.QUEUED,
            )
            session.add(late_job)
            await session.commit()
            with patch(
                "app.application.services.pipeline_runner._try_get_neo4j_driver",
                new=AsyncMock(return_value=None),
            ), patch.object(
                RiskAnalysisStage, "execute", new=AsyncMock(return_value=StageResult(False, "late failure")),
            ):
                assert await run_index_pipeline_for_job(
                    late_job.id, repo_id, workspace_path=str(workspace), session_factory=session_factory
                ) is None
            await session.refresh(late_job)
            assert late_job.status == JobStatus.FAILED
            assert (await RepositoryService(session).get_repository_metrics(repo_id))["files"] == 1
            versions = (await session.execute(select(RepositoryVersion.id))).scalars().all()
            assert set(versions) == {v1, v2}
            files = list((await session.execute(select(FileRecord))).scalars().all())
            assert len(files) == 2  # persisted across 2 versions, metrics count latest only
        await engine.dispose()

    asyncio.run(_run())


def test_organization_tenant_isolation_and_rbac_across_repo_endpoints(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "phase10_rbac.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    proj_a = uuid.uuid4()
    repo_a, repo_public = uuid.uuid4(), uuid.uuid4()
    job_a = uuid.uuid4()
    owner_a, member_a, viewer_a, user_b = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Organization(id=org_a, name="Org A", slug="org-a"),
                Organization(id=org_b, name="Org B", slug="org-b"),
                User(id=owner_a, email="owner@a.test", full_name="Owner A", hashed_password="h", is_active=True),
                User(id=member_a, email="member@a.test", full_name="Member A", hashed_password="h", is_active=True),
                User(id=viewer_a, email="viewer@a.test", full_name="Viewer A", hashed_password="h", is_active=True),
                User(id=user_b, email="user@b.test", full_name="User B", hashed_password="h", is_active=True),
                Membership(organization_id=org_a, user_id=owner_a, role=MemberRole.OWNER),
                Membership(organization_id=org_a, user_id=member_a, role=MemberRole.MEMBER),
                Membership(organization_id=org_a, user_id=viewer_a, role=MemberRole.VIEWER),
                Membership(organization_id=org_b, user_id=user_b, role=MemberRole.OWNER),
                Project(id=proj_a, organization_id=org_a, name="Proj A"),
                Repository(id=repo_a, project_id=proj_a, name="private-a"),
                Repository(id=repo_public, project_id=None, name="unscoped-default"),
                IndexJob(
                    id=job_a,
                    repository_id=repo_a,
                    job_type=JobType.FULL,
                    trigger=JobTrigger.MANUAL,
                    commit_sha="aaa",
                    status=JobStatus.QUEUED,
                ),
            ])
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    hdr_owner = {"Authorization": f"Bearer {create_access_token(str(owner_a))}"}
    hdr_member = {"Authorization": f"Bearer {create_access_token(str(member_a))}"}
    hdr_viewer = {"Authorization": f"Bearer {create_access_token(str(viewer_a))}"}
    hdr_b = {"Authorization": f"Bearer {create_access_token(str(user_b))}"}

    try:
        # Org B user cannot list or access Org A repository or job
        list_b = client.get("/api/v1/repositories", headers=hdr_b)
        assert list_b.status_code == 200
        names_b = {r["name"] for r in list_b.json()}
        assert "private-a" not in names_b
        assert "unscoped-default" in names_b

        for path in [
            f"/api/v1/repositories/{repo_a}",
            f"/api/v1/repositories/{repo_a}/metrics",
            f"/api/v1/repositories/{repo_a}/indexes",
            f"/api/v1/repositories/{repo_a}/graph/summary",
            f"/api/v1/repositories/{repo_a}/graph/nodes",
            f"/api/v1/repositories/{repo_a}/architecture/metrics",
            f"/api/v1/repositories/{repo_a}/symbols",
            f"/api/v1/repositories/{repo_a}/dependencies",
            f"/api/v1/repositories/{repo_a}/cycles",
            f"/api/v1/repositories/{repo_a}/risks",
            f"/api/v1/repositories/{repo_a}/risks/summary",
            f"/api/v1/repositories/{repo_a}/git/commits",
            f"/api/v1/repositories/{repo_a}/chat/sessions",
            f"/api/v1/jobs/{job_a}",
        ]:
            assert client.get(path, headers=hdr_b).status_code == 403, f"Expected 403 on GET {path}"

        assert client.post(
            f"/api/v1/repositories/{repo_a}/impact-analysis",
            json={"target": "Foo"},
            headers=hdr_b,
        ).status_code == 403
        assert client.post(
            f"/api/v1/repositories/{repo_a}/query",
            json={"query": "hello"},
            headers=hdr_b,
        ).status_code == 403
        assert client.post(
            "/api/v1/repositories",
            json={"name": "hijack", "source_type": "github", "source_url": "https://github.com/x/y", "project_id": str(proj_a)},
            headers=hdr_b,
        ).status_code == 403

        # Viewer can read but cannot trigger index, cancel job, or delete repo
        assert client.get(f"/api/v1/repositories/{repo_a}", headers=hdr_viewer).status_code == 200
        assert client.post(f"/api/v1/repositories/{repo_a}/indexes", headers=hdr_viewer).status_code == 403
        assert client.post(f"/api/v1/jobs/{job_a}/cancel", headers=hdr_viewer).status_code == 403
        assert client.delete(f"/api/v1/repositories/{repo_a}", headers=hdr_viewer).status_code == 403

        # Member can cancel job but cannot delete repo
        assert client.delete(f"/api/v1/repositories/{repo_a}", headers=hdr_member).status_code == 403
        assert client.post(f"/api/v1/jobs/{job_a}/cancel", headers=hdr_member).status_code == 200

        # Owner can delete repo
        assert client.delete(f"/api/v1/repositories/{repo_a}", headers=hdr_owner).status_code == 200
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
