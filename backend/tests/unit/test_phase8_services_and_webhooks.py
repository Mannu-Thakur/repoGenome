import asyncio
import hashlib
import hmac
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.application.services.dependency_service import DependencyService
from app.application.services.impact_service import ImpactService
from app.application.services.repository_service import RepositoryService
from app.application.services.risk_service import RiskService
from app.core.config import settings
from app.domain.enums import FindingType, LanguageCode, RiskLevel, SymbolType
from app.domain.models import (
    ApiEndpoint,
    DatabaseEntity,
    Dependency,
    FileRecord,
    Repository,
    RepositoryVersion,
    RiskFinding,
    Symbol,
)
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app


def test_symbol_idor_guard_deleted_repos_weighted_risks_and_db_enrichment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "phase8.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    repo_a = uuid.uuid4()
    repo_b = uuid.uuid4()
    repo_del = uuid.uuid4()
    ver_a, ver_b, ver_del = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    file_a, file_test_id, file_test_noise = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    sym_a, sym_b, sym_short, sym_del = uuid.uuid4(), uuid.uuid4(), uuid.uuid4(), uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Repository(id=repo_a, name="repo-a"),
                Repository(id=repo_b, name="repo-b"),
                Repository(id=repo_del, name="repo-del", deleted_at=datetime.now(timezone.utc)),
                RepositoryVersion(id=ver_a, repository_id=repo_a, commit_sha="aaa"),
                RepositoryVersion(id=ver_b, repository_id=repo_b, commit_sha="bbb"),
                RepositoryVersion(id=ver_del, repository_id=repo_del, commit_sha="ddd"),
                FileRecord(id=file_a, repository_version_id=ver_a, path="app/orders.py", language=LanguageCode.PYTHON, lines=50, content_hash="h", size_bytes=200),
                FileRecord(id=file_test_id, repository_version_id=ver_a, path="tests/test_orders.py", language=LanguageCode.PYTHON, lines=20, content_hash="h", size_bytes=100),
                FileRecord(id=file_test_noise, repository_version_id=ver_a, path="tests/test_video.py", language=LanguageCode.PYTHON, lines=20, content_hash="h", size_bytes=100),
                Symbol(id=sym_a, repository_version_id=ver_a, file_id=file_a, name="OrderHandler", qualified_name="OrderHandler", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=10, start_column=0, end_column=1, complexity=12, signature="def OrderHandler():", content_hash="h"),
                Symbol(id=sym_short, repository_version_id=ver_a, file_id=file_a, name="id", qualified_name="id", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=12, end_line=14, start_column=0, end_column=1, complexity=1, content_hash="h"),
                Symbol(id=sym_b, repository_version_id=ver_b, file_id=file_a, name="SecretB", qualified_name="SecretB", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, content_hash="h"),
                Symbol(id=sym_del, repository_version_id=ver_del, file_id=file_a, name="DeletedSym", qualified_name="DeletedSym", symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON, start_line=1, end_line=2, start_column=0, end_column=1, content_hash="h"),
                Dependency(id=uuid.uuid4(), repository_version_id=ver_a, source_symbol_id=sym_a, target_symbol_id=sym_short, relationship_type="CALLS"),
                Dependency(id=uuid.uuid4(), repository_version_id=ver_a, source_symbol_id=sym_short, target_symbol_id=sym_a, relationship_type="CALLS"),
                ApiEndpoint(id=uuid.uuid4(), repository_version_id=ver_a, path="/orders", method="POST", handler_symbol_id=sym_a),
                DatabaseEntity(id=uuid.uuid4(), repository_version_id=ver_a, name="orders_table", symbol_id=sym_a),
                RiskFinding(
                    id=uuid.uuid4(), repository_version_id=ver_a, finding_type=FindingType.GOD_CLASS,
                    severity=RiskLevel.LOW, score=15.0, target_type="SYMBOL", target_id="app/orders.py",
                    target_name="OrderHandler", description="Low risk", explanation="Low", graph_node_id=str(sym_a),
                ),
                RiskFinding(
                    id=uuid.uuid4(), repository_version_id=ver_a, finding_type=FindingType.CIRCULAR_DEPENDENCY,
                    severity=RiskLevel.CRITICAL, score=90.0, target_type="SYMBOL", target_id="app/orders.py",
                    target_name="OrderHandler", description="Crit risk", explanation="Crit", graph_node_id=str(sym_a),
                ),
                RiskFinding(
                    id=uuid.uuid4(), repository_version_id=ver_del, finding_type=FindingType.GOD_CLASS,
                    severity=RiskLevel.HIGH, score=80.0, target_type="SYMBOL", target_id="x.py",
                    target_name="DeletedSym", description="Hidden", explanation="Hidden",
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

    try:
        # Cross-repo IDOR rejected
        assert client.get(f"/api/v1/repositories/{repo_a}/symbols/{sym_b}").status_code == 404
        # Soft-deleted repo symbol rejected
        assert client.get(f"/api/v1/repositories/{repo_del}/symbols/{sym_del}").status_code == 404

        # Valid symbol includes enriched location/complexity metadata
        ok_sym = client.get(f"/api/v1/repositories/{repo_a}/symbols/{sym_a}")
        assert ok_sym.status_code == 200
        sym_body = ok_sym.json()
        assert sym_body["file_path"] == "app/orders.py"
        assert sym_body["complexity"] == 12
        assert sym_body["signature"] == "def OrderHandler():"

        # Impact request validation rejects depth > 6
        assert client.post(f"/api/v1/repositories/{repo_a}/impact-analysis", json={"target": "OrderHandler", "depth": 99}).status_code == 422

        # Short symbol name 'id' does not falsely match 'test_video.py'
        async def _check_services():
            async with session_factory() as session:
                endpoint = await ImpactService(session).calculate_impact(
                    repo_a, {"target": "POST /orders", "depth": 1}
                )
                assert endpoint["found_target"]
                assert endpoint["affected_components"][0]["id"] == str(sym_a)
                wrong_method = await ImpactService(session).calculate_impact(
                    repo_a, {"target": "DELETE /orders", "depth": 1}
                )
                assert not wrong_method["found_target"]
                imp = await ImpactService(session).calculate_impact(repo_a, {"target": "id", "depth": 1})
                assert all("video" not in t["testPath"] for t in imp["affected_tests"])
                del_imp = await ImpactService(session).calculate_impact(repo_del, {"target": "DeletedSym"})
                assert del_imp["found_target"] is False

                deps = await DependencyService(session).get_dependencies(repo_a)
                assert deps[0]["tables"] == ["orders_table"]
                cycles = await DependencyService(session).get_cycles(repo_a)
                assert len(cycles) == 1
                assert await DependencyService(session).get_dependencies(repo_del) == []

                risk_summary = await RiskService(session).get_risk_summary(repo_a)
                assert risk_summary["total_findings"] == 2
                assert risk_summary["findings_by_type"] == {"god_class": 1, "circular_dependency": 1}
                # Weighted: 1 CRITICAL (25) + 1 LOW (2) = 27
                assert risk_summary["risk_score"] == 27
                assert (await RiskService(session).get_risk_summary(repo_del))["total_findings"] == 0

                metrics = await RepositoryService(session).get_metrics_batch([repo_a, repo_b, repo_del])
                assert metrics[repo_a]["symbols"] == 2
                assert metrics[repo_a]["apis"] == 1
                assert metrics[repo_a]["risks"] == 2
                assert metrics[repo_b]["symbols"] == 1
                assert metrics[repo_del]["symbols"] == 0

                for i in range(51):
                    session.add(Symbol(
                        id=uuid.uuid4(), repository_version_id=ver_a, file_id=file_a,
                        name=f"helper{i}", qualified_name=f"orders.helper{i}",
                        symbol_type=SymbolType.FUNCTION, language=LanguageCode.PYTHON,
                        start_line=1, end_line=2, start_column=0, end_column=1, content_hash="h",
                    ))
                await session.flush()
                result = await ImpactService(session).calculate_impact(repo_a, {"target": "app/orders.py"})
                assert result["affected_symbols_count"] == 53
                assert result["truncated"] and len(result["affected_components"]) == 50

        asyncio.run(_check_services())

        # Paginated risks expose target_name and graph_node_id
        r_page = client.get(f"/api/v1/repositories/{repo_a}/risks?limit=1&offset=0")
        assert r_page.status_code == 200
        assert len(r_page.json()) == 1
        assert r_page.json()[0]["severity"] == "CRITICAL"
        assert r_page.json()[0]["target_name"] == "OrderHandler"
        assert r_page.json()[0]["graph_node_id"] == str(sym_a)
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_github_webhook_delivery_replay_deduplication(monkeypatch: pytest.MonkeyPatch):
    secret = "test-wh-secret"
    monkeypatch.setattr(settings.github, "app_webhook_secret", secret)
    monkeypatch.setattr(settings, "app_env", "development")

    payload = {"ref": "refs/heads/main", "repository": {"html_url": "https://github.com/org/repo"}}
    raw = json.dumps(payload).encode("utf-8")
    sig = "sha256=" + hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    delivery_id = f"dlv-{uuid.uuid4()}"
    headers = {
        "Content-Type": "application/json",
        "X-Hub-Signature-256": sig,
        "X-GitHub-Event": "ping",
        "X-GitHub-Delivery": delivery_id,
    }

    client = TestClient(app)
    with patch("app.infrastructure.redis.client.get_redis_client", return_value=None):
        first = client.post("/api/v1/webhooks/github", content=raw, headers=headers)
        second = client.post("/api/v1/webhooks/github", content=raw, headers=headers)

    assert first.status_code == 200
    assert first.json()["duplicate"] is False
    assert second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["queued"] is False
