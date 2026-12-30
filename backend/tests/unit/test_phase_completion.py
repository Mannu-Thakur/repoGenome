import asyncio
import hashlib
import hmac
import io
import json
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.services.auth_service import AuthService
from app.application.services.dependency_service import DependencyService
from app.application.services.git_service import GitService
from app.application.services.impact_service import ImpactService
from app.application.services.index_service import IndexService
from app.application.services.risk_service import RiskService
from app.core.config import settings
from app.core.exceptions import ArchiveSecurityError, ConfigurationError
from app.domain.enums import (
    FindingType,
    JobStatus,
    JobTrigger,
    JobType,
    LanguageCode,
    RiskLevel,
    SourceType,
    SymbolType,
)
from app.domain.models import (
    ApiEndpoint,
    Dependency,
    FileRecord,
    Repository,
    RepositorySource,
    RepositoryVersion,
    RiskFinding,
    Symbol,
)
from app.infrastructure.filesystem.archive import SecureArchiveExtractor
from app.infrastructure.llm.factory import get_llm_provider
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.infrastructure.postgres.repositories.repository_repository import RepositoryRepository
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.schemas.auth import RegisterRequest


def _make_isolated_session_factory(tmp_path: Path):
    db_file = tmp_path / "test_phase.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)

    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init())
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def _create_client_with_db(session_factory):
    async def _override_get_db():
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = _override_get_db
    return TestClient(app)


def test_health_version_matches_app_version(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)
        res = client.get("/api/v1/health/version")
        assert res.status_code == 200
        assert res.json()["version"] == app.version
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_organizations_crud_members_and_rbac(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)

        # Register owner and invitee
        r1 = client.post(
            "/api/v1/auth/register",
            json={"email": "owner@example.com", "password": "Password123!", "full_name": "Owner User"},
        )
        assert r1.status_code == 200
        owner_id = r1.json()["id"]

        r2 = client.post(
            "/api/v1/auth/register",
            json={"email": "member@example.com", "password": "Password123!", "full_name": "Member User"},
        )
        assert r2.status_code == 200
        member_id = r2.json()["id"]

        owner_token = client.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "Password123!"},
        ).json()["access_token"]
        member_token = client.post(
            "/api/v1/auth/login",
            json={"email": "member@example.com", "password": "Password123!"},
        ).json()["access_token"]

        owner_headers = {"Authorization": f"Bearer {owner_token}"}
        member_headers = {"Authorization": f"Bearer {member_token}"}

        # Create org
        create_res = client.post("/api/v1/organizations", json={"name": "Acme Arch"}, headers=owner_headers)
        assert create_res.status_code == 201
        org = create_res.json()
        org_id = org["id"]
        assert org["name"] == "Acme Arch"
        assert org["slug"] == "acme-arch"
        assert org["role"] == "owner"

        # List orgs for owner
        orgs_res = client.get("/api/v1/organizations", headers=owner_headers)
        assert orgs_res.status_code == 200
        assert len(orgs_res.json()) == 1

        # Non-member forbidden
        assert client.get(f"/api/v1/organizations/{org_id}", headers=member_headers).status_code == 403

        # Cannot remove last owner
        rm_last = client.delete(f"/api/v1/organizations/{org_id}/members/{owner_id}", headers=owner_headers)
        assert rm_last.status_code == 409

        # Invite member
        invite_res = client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "member@example.com", "role": "viewer"},
            headers=owner_headers,
        )
        assert invite_res.status_code == 201

        # List members
        members_res = client.get(f"/api/v1/organizations/{org_id}/members", headers=member_headers)
        assert members_res.status_code == 200
        assert len(members_res.json()) == 2

        # Viewer cannot update org
        assert client.patch(f"/api/v1/organizations/{org_id}", json={"name": "Hacked"}, headers=member_headers).status_code == 403

        # Owner updates org name and member role
        patch_res = client.patch(f"/api/v1/organizations/{org_id}", json={"name": "Acme Platform"}, headers=owner_headers)
        assert patch_res.status_code == 200
        assert patch_res.json()["name"] == "Acme Platform"

        role_res = client.patch(
            f"/api/v1/organizations/{org_id}/members/{member_id}",
            json={"role": "admin"},
            headers=owner_headers,
        )
        assert role_res.status_code == 200
        assert role_res.json()["role"] == "admin"

        # Remove member
        del_res = client.delete(f"/api/v1/organizations/{org_id}/members/{member_id}", headers=owner_headers)
        assert del_res.status_code == 200
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_indexes_jobs_lifecycle_and_listing(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)

    async def _seed():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="local-test-repo")
            src = RepositorySource(
                id=uuid.uuid4(),
                repository_id=repo.id,
                source_type=SourceType.LOCAL,
                source_url=str(tmp_path),
            )
            session.add_all([repo, src])
            await session.commit()
            return repo.id

    repo_id = asyncio.run(_seed())
    try:
        client = _create_client_with_db(session_factory)

        # Create job via service without spawning background task, then cancel via API
        async def _create_job():
            async with session_factory() as session:
                svc = IndexService(session)
                return await svc.submit_index_job(repo_id, job_type=JobType.FULL, trigger=JobTrigger.MANUAL, run_async=False)

        job = asyncio.run(_create_job())
        assert job.status == JobStatus.QUEUED

        list_res = client.get(f"/api/v1/repositories/{repo_id}/indexes")
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1
        assert list_res.json()[0]["job_id"] == str(job.id)

        get_res = client.get(f"/api/v1/jobs/{job.id}")
        assert get_res.status_code == 200
        assert get_res.json()["status"] == "queued"
        duplicate = client.post(f"/api/v1/repositories/{repo_id}/indexes")
        assert duplicate.status_code == 409

        cancel_res = client.post(f"/api/v1/jobs/{job.id}/cancel")
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "cancelled"

        # Verify IndexJobRepository.complete_job uses real column names
        async def _complete_job():
            async with session_factory() as session:
                job_repo = IndexJobRepository(session)
                j2 = await job_repo.create_job(repo_id, JobType.FULL, JobTrigger.MANUAL, "head")
                await job_repo.complete_job(j2.id, symbols_extracted=12, nodes_created=12, edges_created=5)
                await session.commit()
                fetched = await job_repo.get(j2.id)
                assert fetched.status == JobStatus.COMPLETED
                assert fetched.progress == 100
                assert fetched.graph_nodes_created == 12
                assert fetched.graph_edges_created == 5

        asyncio.run(_complete_job())
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_real_impact_dependencies_and_risk_filtering(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="graph-repo")
            version = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="abc123")
            f_api = FileRecord(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                path="app/api/orders.py",
                language=LanguageCode.PYTHON,
                lines=40,
                size_bytes=900,
                content_hash="h1",
            )
            f_svc = FileRecord(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                path="app/services/order_service.py",
                language=LanguageCode.PYTHON,
                lines=80,
                size_bytes=1800,
                content_hash="h2",
            )
            f_model = FileRecord(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                path="app/models/order_repository.py",
                language=LanguageCode.PYTHON,
                lines=35,
                size_bytes=700,
                content_hash="h3",
            )
            f_test = FileRecord(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                path="tests/unit/test_orderservice.py",
                language=LanguageCode.PYTHON,
                lines=25,
                size_bytes=450,
                content_hash="h4",
            )
            s_handler = Symbol(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                file_id=f_api.id,
                name="create_order",
                qualified_name="orders.create_order",
                symbol_type=SymbolType.FUNCTION,
                language=LanguageCode.PYTHON,
                start_line=1,
                end_line=20,
                start_column=0,
                end_column=0,
                complexity=3,
                content_hash="h1",
            )
            s_service = Symbol(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                file_id=f_svc.id,
                name="OrderService",
                qualified_name="order_service.OrderService",
                symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON,
                start_line=1,
                end_line=60,
                start_column=0,
                end_column=0,
                complexity=6,
                content_hash="h2",
            )
            s_repo = Symbol(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                file_id=f_model.id,
                name="OrderRepository",
                qualified_name="order_repository.OrderRepository",
                symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON,
                start_line=1,
                end_line=30,
                start_column=0,
                end_column=0,
                complexity=2,
                content_hash="h3",
            )
            d1 = Dependency(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                source_symbol_id=s_handler.id,
                target_symbol_id=s_service.id,
                relationship_type="CALLS",
            )
            d2 = Dependency(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                source_symbol_id=s_service.id,
                target_symbol_id=s_repo.id,
                relationship_type="CALLS",
            )
            api = ApiEndpoint(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                path="/orders",
                method="POST",
                handler_symbol_id=s_handler.id,
            )
            risk_high = RiskFinding(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                finding_type=FindingType.GOD_CLASS,
                severity=RiskLevel.HIGH,
                score=78.5,
                target_type="FILE",
                target_id="app/services/order_service.py",
                target_name="order_service.py",
                description="Large service file",
                explanation="Too many responsibilities",
                evidence={"lines": 280},
                recommendations=["Split service"],
            )
            risk_low = RiskFinding(
                id=uuid.uuid4(),
                repository_version_id=version.id,
                finding_type=FindingType.EXCESSIVE_COMPLEXITY,
                severity=RiskLevel.LOW,
                score=22.0,
                target_type="FILE",
                target_id="app/api/orders.py",
                target_name="orders.py",
                description="Moderate branching",
                explanation="Consider helper",
                evidence={"lines": 90},
                recommendations=["Extract helper"],
            )
            session.add_all([repo, version, f_api, f_svc, f_model, f_test, s_handler, s_service, s_repo, d1, d2, api, risk_high, risk_low])
            await session.commit()

            # Dependency matrix links real handler -> OrderService (no hardcoded fakes)
            dep_svc = DependencyService(session)
            matrix = await dep_svc.get_dependencies(repo.id)
            assert len(matrix) == 1
            assert matrix[0]["handler"] == "orders.create_order"
            assert matrix[0]["services"] == ["OrderService"]
            assert matrix[0]["tables"] == []

            # Real BFS impact traversal finds connected symbols & real test file
            imp_svc = ImpactService(session)
            impact = await imp_svc.calculate_impact(repo.id, {"target": "OrderService", "depth": 2})
            assert impact["found_target"] is True
            affected_names = {c["name"] for c in impact["affected_components"]}
            assert {"OrderService", "create_order", "OrderRepository"}.issubset(affected_names)
            assert any(t["testPath"] == "tests/unit/test_orderservice.py" for t in impact["affected_tests"])

            # Unknown demo keyword MUST NOT return fabricated mock_nodes
            missing = await imp_svc.calculate_impact(repo.id, {"target": "PaymentService", "depth": 3})
            assert missing["found_target"] is False
            assert missing["affected_components"] == []

            # Risk service returns score and respects filters
            risk_svc = RiskService(session)
            all_risks = await risk_svc.get_risks(repo.id)
            assert len(all_risks) == 2
            assert any(r["score"] == 78.5 for r in all_risks)
            high_only = await risk_svc.get_risks(repo.id, severity="HIGH")
            assert len(high_only) == 1
            assert high_only[0]["score"] == 78.5
            god_only = await risk_svc.get_risks(repo.id, finding_type="god_class")
            assert len(god_only) == 1

            # RepositoryRepository.get_with_source works with `sources`
            repo_repo = RepositoryRepository(session)
            pair = await repo_repo.get_with_source(repo.id)
            assert pair is not None
            assert pair[0].id == repo.id

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_queries_router_mounted(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)
        repo_id = uuid.uuid4()
        path = f"/api/v1/repositories/{repo_id}/query"
        assert client.post(path, json={"query": "Missing repo"}).status_code == 404

        async def seed_repo() -> None:
            async with session_factory() as session:
                session.add(Repository(id=repo_id, name="query-test"))
                await session.commit()

        asyncio.run(seed_repo())
        res = client.post(path, json={"query": "Where is auth handled?"})
        assert res.status_code == 200
        body = res.json()
        assert "answer" in body
        assert "confidence" in body
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_auth_service_and_llm_factory(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)

    async def _run():
        async with session_factory() as session:
            svc = AuthService(session)
            user = await svc.register_user(
                RegisterRequest(email="svc@example.com", password="Password123!", full_name="Svc User")
            )
            authed = await svc.authenticate_user("svc@example.com", "Password123!")
            assert authed is not None and authed.id == user.id
            tok = svc.create_token_for_user(user)
            assert tok.access_token and tok.refresh_token and tok.expires_in > 0

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())

    with patch.object(settings.llm, "provider", "openai"), patch.object(settings.llm, "api_key", None):
        with pytest.raises(ConfigurationError):
            get_llm_provider()


def test_archive_extractor_blocks_traversal_and_symlinks(tmp_path):
    extractor = SecureArchiveExtractor()
    dest = tmp_path / "extract"

    # Sibling-prefix traversal attack
    evil_zip = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil_zip, "w") as zf:
        zf.writestr("../extract_evil/pwn.py", "print('pwn')")
    with pytest.raises(ArchiveSecurityError):
        extractor.extract_zip(evil_zip, dest)

    # Symlink entry attack
    sym_zip = tmp_path / "sym.zip"
    with zipfile.ZipFile(sym_zip, "w") as zf:
        zi = zipfile.ZipInfo("link.py")
        zi.external_attr = 0o120777 << 16
        zf.writestr(zi, "/etc/passwd")
    with pytest.raises(ArchiveSecurityError):
        extractor.extract_zip(sym_zip, dest)


def test_repository_zip_upload_endpoint(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)

        # Reject non-zip
        bad = client.post(
            "/api/v1/repositories/upload",
            files={"file": ("repo.txt", b"hello", "text/plain")},
        )
        assert bad.status_code == 400

        # Valid zip
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as zf:
            zf.writestr("sample.py", "def hello():\n    return 'world'\n")
        buf.seek(0)

        with patch(
            "app.application.services.repository_service.RepositoryService._background_index"
        ) as mock_bg:
            mock_bg.return_value = None
            res = client.post(
                "/api/v1/repositories/upload",
                data={"name": "zip-demo", "branch": "main"},
                files={"file": ("zip-demo.zip", buf.getvalue(), "application/zip")},
            )
            assert res.status_code == 200
            assert res.json()["name"] == "zip-demo"
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_github_webhook_hmac_validation(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)
        payload = {"ref": "refs/heads/main", "commits": []}
        body = json.dumps(payload).encode("utf-8")

        assert client.post("/api/v1/webhooks/github", content=body, headers={"Content-Type": "application/json"}).status_code == 400

        with patch.object(settings.github, "app_webhook_secret", "top-secret"):
            bad_sig = client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=wrong", "X-GitHub-Event": "push"},
            )
            assert bad_sig.status_code == 401

            good_sig = "sha256=" + hmac.new(b"top-secret", body, hashlib.sha256).hexdigest()
            delivery_id = str(uuid.uuid4())
            # Graceful ack even when Celery worker queue is unavailable
            fallback_res = client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={"Content-Type": "application/json", "X-Hub-Signature-256": good_sig, "X-GitHub-Event": "push", "X-GitHub-Delivery": delivery_id},
            )
            assert fallback_res.status_code == 200
            assert fallback_res.json()["event"] == "push"
            assert fallback_res.json()["queued"] is False

            # Verify dispatch path when Celery task module is available
            import sys
            import types
            from unittest.mock import MagicMock

            fake_task_mod = types.ModuleType("app.workers.tasks.webhook_tasks")
            fake_task = MagicMock()
            fake_task_mod.process_github_webhook = fake_task
            with patch.dict(sys.modules, {"app.workers.tasks.webhook_tasks": fake_task_mod}):
                ok_res = client.post(
                    "/api/v1/webhooks/github",
                    content=body,
                    headers={"Content-Type": "application/json", "X-Hub-Signature-256": good_sig, "X-GitHub-Event": "push", "X-GitHub-Delivery": delivery_id},
                )
                assert ok_res.status_code == 200
                assert ok_res.json()["event"] == "push"
                assert ok_res.json()["queued"] is True
                fake_task.delay.assert_called_once()
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_git_service_reads_real_commits(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="repoGenome/backend")
            session.add(repo)
            await session.commit()

            svc = GitService(session)
            commits = await svc.list_commits(repo.id, max_count=5)
            assert len(commits) >= 1
            assert "short_sha" in commits[0] and "message" in commits[0]

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())
