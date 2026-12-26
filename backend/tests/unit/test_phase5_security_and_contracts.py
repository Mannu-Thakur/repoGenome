import asyncio
import re
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import create_access_token
from app.domain.models import ChatSession, Repository, User
from app.infrastructure.neo4j.queries.dependency_queries import DependencyQueries
from app.infrastructure.neo4j.queries.impact_queries import ImpactQueries
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app


def _make_fake_neo4j_driver(captured: list[tuple[str, dict]], rows: list[dict] | None = None):
    async def _run(query, params=None):
        captured.append((query, params or {}))

        async def _gen():
            for row in (rows or []):
                yield row

        return _gen()

    sess = MagicMock()
    sess.run = AsyncMock(side_effect=_run)
    sess.__aenter__ = AsyncMock(return_value=sess)
    sess.__aexit__ = AsyncMock(return_value=None)
    drv = MagicMock()
    drv.session.return_value = sess
    return drv


def test_neo4j_queries_block_cypher_injection_and_avoid_apoc_and_param_bounds():
    captured: list[tuple[str, dict]] = []
    driver = _make_fake_neo4j_driver(
        captured,
        rows=[{"cycle": ["a", "b"]}, {"cycle": ["b", "a"]}],
    )
    dep_q = DependencyQueries(driver)
    impact_captured: list[tuple[str, dict]] = []
    impact_driver = _make_fake_neo4j_driver(
        impact_captured,
        rows=[{"affected": {"id": "s2", "name": "Caller"}, "depth": 1, "node_labels": ["Symbol"], "rel_path": ["IMPORTS"]}],
    )
    imp_q = ImpactQueries(impact_driver)

    async def _run():
        await dep_q.find_callers("sym-1", depth=999)
        await dep_q.find_dependencies("sym-1", ["CALLS", "EVIL}]->(x) MATCH (y"], depth=50)
        cycles = await dep_q.find_cycles("ver-1", max_length=99)
        impact_rows = await imp_q.traverse_impact("sym-1", max_depth=99, rel_types=["BAD_REL", "IMPORTS"])
        return cycles, impact_rows

    cycles, impact_rows = asyncio.run(_run())
    assert len(cycles) == 1  # deduplicated canonical cycle
    assert len(impact_rows) == 1

    callers_cypher, callers_params = captured[0]
    assert "*1..10]" in callers_cypher
    assert "$depth" not in callers_cypher
    assert "depth" not in callers_params

    deps_cypher, _ = captured[1]
    assert "EVIL" not in deps_cypher
    assert "MATCH (y" not in deps_cypher
    assert "[:CALLS*1..10]" in deps_cypher

    cycles_cypher, _ = captured[2]
    assert "apoc.algo.scc" not in cycles_cypher
    assert "*2..8]" in cycles_cypher

    impact_cypher, impact_params = impact_captured[0]
    assert "BAD_REL" not in impact_cypher
    assert "[:IMPORTS*1..10]" in impact_cypher
    assert "$max_depth" not in impact_cypher
    assert "max_depth" not in impact_params


def test_chat_session_cross_user_isolation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "phase5_iso.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    user_a_id = uuid.uuid4()
    user_b_id = uuid.uuid4()
    repo_id = uuid.uuid4()
    session_id = uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all(
                [
                    User(id=user_a_id, email="a@example.com", full_name="User A", hashed_password="h", is_active=True),
                    User(id=user_b_id, email="b@example.com", full_name="User B", hashed_password="h", is_active=True),
                    Repository(id=repo_id, name="iso-repo"),
                    ChatSession(id=session_id, user_id=user_a_id, title=f"repogenome_repo_id:{repo_id}|Private"),
                ]
            )
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    token_b = create_access_token(str(user_b_id))
    headers_b = {"Authorization": f"Bearer {token_b}"}

    try:
        assert client.get(f"/api/v1/chat/sessions/{session_id}/messages", headers=headers_b).status_code == 403
        assert (
            client.post(
                f"/api/v1/chat/sessions/{session_id}/messages",
                json={"message": "sneaky read"},
                headers=headers_b,
            ).status_code
            == 403
        )
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_docs_api_routes_match_openapi_schema():
    docs_path = Path(__file__).resolve().parents[3] / "docs" / "api.md"
    docs_text = docs_path.read_text(encoding="utf-8")
    openapi_paths = set(app.openapi()["paths"].keys())

    # Every documented HTTP path in docs/api.md must exist in OpenAPI
    documented = re.findall(r"`(?:GET|POST|PUT|DELETE|PATCH)\s+(/[a-zA-Z0-9_/{}/-]+)`", docs_text)
    assert documented, "Expected documented routes in docs/api.md"
    missing = [route for route in documented if route not in openapi_paths]
    assert not missing, f"Routes documented in docs/api.md missing from OpenAPI: {missing}"
