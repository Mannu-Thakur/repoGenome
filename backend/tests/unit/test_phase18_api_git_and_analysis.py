import asyncio
import io
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import networkx as nx
import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.analysis.impact.engine import ImpactAnalysisEngine
from app.analysis.risk.calculator import RiskCalculator
from app.analysis.risk.policy import RiskPolicy
from app.analysis.risk.rules import RiskRuleEngine
from app.api.v1.audit import list_audit_events
from app.api.v1.auth import UserCreate, UserLogin, login, register
from app.api.v1.repositories import upload_repository_archive
from app.api.v1.users import UserUpdate, update_my_profile
from app.application.services.git_service import GitService
from app.core.config import settings
from app.domain.models import Organization, Repository, RepositorySource, User
from app.domain.enums import SourceType
from app.infrastructure.git.analyzer import GitAnalyzer
from app.infrastructure.postgres.base import Base


def test_git_analyzer_context_manager_and_churn_guards(tmp_path: Path):
    fake_repo = MagicMock()
    fake_repo.git.log.return_value = ""
    with patch("app.infrastructure.git.analyzer.git.Repo", return_value=fake_repo):
        with GitAnalyzer(tmp_path) as analyzer:
            churn = analyzer.compute_file_churn(["-bad", "good.py"], days=-10)
    assert churn["-bad"].commit_count == 0
    assert churn["good.py"].commit_count == 0
    fake_repo.git.log.assert_called_once_with("--since=1 days ago", "--follow", "--format=%H", "--", "good.py")
    fake_repo.close.assert_called_once()


def test_git_service_blocks_external_local_dir_in_production(tmp_path: Path):
    db_file = tmp_path / "phase18_git.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    ext_repo = tmp_path / "external_repo"
    (ext_repo / ".git").mkdir(parents=True)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            repo_id = uuid.uuid4()
            session.add(Repository(id=repo_id, name="ext"))
            session.add(
                RepositorySource(
                    id=uuid.uuid4(),
                    repository_id=repo_id,
                    source_type=SourceType.LOCAL,
                    source_url=str(ext_repo),
                )
            )
            await session.commit()

            svc = GitService(session)
            with patch.object(settings, "app_env", "production"):
                assert await svc._resolve_local_git_dir(repo_id) is None
            with patch.object(settings, "app_env", "development"):
                assert await svc._resolve_local_git_dir(repo_id) == ext_repo
        await engine.dispose()

    asyncio.run(_run())


def test_auth_email_normalization_and_integrity_error(tmp_path: Path):
    db_file = tmp_path / "phase18_auth.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            created = await register(
                UserCreate(email="Alice@Example.COM", password="password123", full_name="  Alice  "),
                db=session,
            )
            assert created["email"] == "alice@example.com"
            assert created["full_name"] == "Alice"

            tokens = await login(
                UserLogin(email="ALICE@example.com", password="password123"),
                db=session,
            )
            assert tokens["access_token"]

            # Duplicate with different case rejected
            with pytest.raises(HTTPException) as exc:
                await register(
                    UserCreate(email="alice@EXAMPLE.com", password="password123", full_name="Alice2"),
                    db=session,
                )
            assert exc.value.status_code == 400

            # Race IntegrityError mapped to 400 cleanly
            with patch.object(session, "commit", AsyncMock(side_effect=IntegrityError("stmt", {}, Exception("dup")))):
                with pytest.raises(HTTPException) as race_exc:
                    await register(
                        UserCreate(email="bob@example.com", password="password123", full_name="Bob"),
                        db=session,
                    )
                assert race_exc.value.status_code == 400
        await engine.dispose()

    asyncio.run(_run())


def test_users_whitespace_name_and_audit_superuser(tmp_path: Path):
    db_file = tmp_path / "phase18_users_audit.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def _run():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            admin = User(
                id=uuid.uuid4(),
                email="admin@example.com",
                hashed_password="x",
                full_name="Admin",
                is_active=True,
                is_superuser=True,
            )
            org = Organization(id=uuid.uuid4(), name="Acme", slug="acme")
            session.add_all([admin, org])
            await session.commit()

            with pytest.raises(HTTPException) as exc:
                await update_my_profile(UserUpdate(full_name="   "), current_user=admin, db=session)
            assert exc.value.status_code == 422

            # Superuser gets 404 for missing org and 200 for existing org
            with pytest.raises(HTTPException) as not_found_exc:
                await list_audit_events(
                    organization_id=str(uuid.uuid4()),
                    action=None,
                    limit=10,
                    current_user=admin,
                    db=session,
                )
            assert not_found_exc.value.status_code == 404

            logs = await list_audit_events(
                organization_id=str(org.id),
                action=None,
                limit=10,
                current_user=admin,
                db=session,
            )
            assert logs == []
        await engine.dispose()

    asyncio.run(_run())


def test_upload_rejects_empty_zip():
    fake_file = SimpleNamespace(filename="repo.zip", read=AsyncMock(return_value=b""))
    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            upload_repository_archive(
                file=fake_file,
                name="demo",
                branch=None,
                project_id=None,
                service=MagicMock(),
                db=MagicMock(),
                current_user=None,
            )
        )
    assert exc.value.status_code == 400
    assert "empty" in exc.value.detail.lower()


def test_impact_engine_deque_and_risk_calculator_clamping():
    g = nx.DiGraph()
    g.add_node("a", type="service")
    g.add_node("b", type="api")
    g.add_edge("b", "a", weight="not-a-number")
    res = ImpactAnalysisEngine(g).analyze_impact("a", max_depth=-5)
    assert res.blast_radius.total_affected_nodes == 0
    assert res.blast_radius.max_depth == 0

    res2 = ImpactAnalysisEngine(g).analyze_impact("a", max_depth=2)
    assert res2.blast_radius.total_affected_nodes == 1
    assert len(res2.affected_apis) == 1

    calc = RiskCalculator(RiskPolicy(), RiskRuleEngine())
    summary = calc.calculate_risk(
        "s1",
        "symbol",
        {"complexity": -10, "churn": -5, "fan_in": 0, "fan_out": 0, "centrality": -1, "test_coverage": 2.5},
    )
    assert 0.0 <= summary.overall_risk_score <= 100.0
