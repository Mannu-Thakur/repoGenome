import asyncio
import uuid
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.analysis.api_analysis.extractors.express_extractor import ExpressExtractor
from app.analysis.api_analysis.extractors.fastapi_extractor import FastAPIExtractor
from app.analysis.api_analysis.extractors.spring_extractor import SpringExtractor
from app.analysis.database_analysis.extractors.raw_sql import RawSQLExtractor
from app.analysis.database_analysis.extractors.sqlalchemy import SQLAlchemyExtractor
from app.core.config import settings
from app.domain.enums import JobTrigger, JobType
from app.domain.models import ApiEndpoint, Dependency, FileRecord, Repository, RepositoryVersion, Symbol
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.repositories.index_job_repository import IndexJobRepository
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.workers.pipelines.index_pipeline import IndexPipeline


def _make_isolated_session_factory(tmp_path: Path):
    db_file = tmp_path / "test_phase2.db"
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


def test_real_extractors_fastapi_express_spring_sqlalchemy_rawsql():
    py_api = '''
from fastapi import APIRouter, Depends
router = APIRouter(prefix="/v1/items")

def get_user():
    return "u"

@router.post("/create", response_model=dict)
async def create_item(payload: ItemCreate, user=Depends(get_user)):
    return {"ok": True}
'''
    fa_eps = FastAPIExtractor().extract_from_source(py_api, "items.py")
    assert len(fa_eps) == 1
    assert fa_eps[0].path == "/v1/items/create"
    assert fa_eps[0].http_methods == ["POST"]
    assert fa_eps[0].handler.handler_name == "create_item"
    assert fa_eps[0].handler.auth_dependencies[0].dependency_name == "get_user"

    ts_api = "router.get('/users/:id', getUserHandler);\napp.delete(\"/users/:id\", removeUser);\n"
    ex_eps = ExpressExtractor().extract_from_source(ts_api, "users.ts")
    assert [(e.http_methods[0], e.path, e.handler.handler_name) for e in ex_eps] == [
        ("GET", "/users/:id", "getUserHandler"),
        ("DELETE", "/users/:id", "removeUser"),
    ]

    java_api = '''
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    @GetMapping("/{id}")
    public Order getOrder(String id) { return null; }
}
'''
    sp_eps = SpringExtractor().extract_from_source(java_api, "OrderController.java")
    assert len(sp_eps) == 1
    assert sp_eps[0].path == "/api/orders/{id}"
    assert sp_eps[0].http_methods == ["GET"]
    assert sp_eps[0].handler.handler_name == "getOrder"

    py_model = '''
class Account(Base):
    __tablename__ = "accounts"
    id = Column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String)
'''
    models = SQLAlchemyExtractor().extract_models_from_source(py_model, "models.py")
    assert len(models) == 1
    assert models[0].table_name == "accounts"
    assert set(models[0].columns) == {"id", "email"}

    sql_src = "q1 = 'SELECT * FROM accounts WHERE id = 1'\nq2 = 'INSERT INTO audit_logs VALUES (1)'\n"
    sql_queries = asyncio.run(RawSQLExtractor().extract_raw_sql(sql_src, "repo.py"))
    assert [(q.operation_type, q.tables_involved[0]) for q in sql_queries] == [
        ("SELECT", "accounts"),
        ("INSERT", "audit_logs"),
    ]


def test_full_16_stage_index_pipeline_end_to_end(tmp_path):
    workspace = tmp_path / "sample_repo"
    workspace.mkdir()
    (workspace / "pyproject.toml").write_text('[project]\ndependencies = ["fastapi", "sqlalchemy", "celery"]\n')
    (workspace / "app.py").write_text(
        '''
from fastapi import APIRouter
router = APIRouter(prefix="/api")

def helper_fn():
    return "SELECT id FROM widgets"

@router.get("/widgets")
def list_widgets():
    return helper_fn()

class Widget(Base):
    __tablename__ = "widgets"
    id = Column(Integer, primary_key=True)
''',
        encoding="utf-8",
    )
    (workspace / "server.ts").write_text("router.post('/events', handleEvent);\n", encoding="utf-8")

    engine, session_factory = _make_isolated_session_factory(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="pipeline-demo")
            version = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="abc")
            session.add_all([repo, version])
            await session.flush()

            job_repo = IndexJobRepository(session)
            job = await job_repo.create_job(repo.id, JobType.FULL, JobTrigger.MANUAL, "abc")
            await session.commit()

            pipeline = IndexPipeline()
            ctx = await pipeline.execute(
                job_id=str(job.id),
                workspace_path=str(workspace),
                repository_id=str(repo.id),
                repository_version_id=str(version.id),
                db_session=session,
            )

            assert sorted(ctx.data["files"]) == ["app.py", "server.ts"]
            assert ctx.data["graph_built"] is True
            assert len(ctx.data["apis"]) >= 2
            assert len(ctx.data["database"]) == 1
            assert len(ctx.data["sql_queries"]) >= 1
            assert len(ctx.data["chunks"]) >= 1
            assert len(ctx.data["calls"]) >= 1

            # Verify DB rows persisted
            files_db = list((await session.execute(select(FileRecord).where(FileRecord.repository_version_id == version.id))).scalars().all())
            syms_db = list((await session.execute(select(Symbol).where(Symbol.repository_version_id == version.id))).scalars().all())
            deps_db = list((await session.execute(select(Dependency).where(Dependency.repository_version_id == version.id))).scalars().all())
            apis_db = list((await session.execute(select(ApiEndpoint).where(ApiEndpoint.repository_version_id == version.id))).scalars().all())
            assert len(files_db) == 2
            assert len(syms_db) >= 2
            assert len(deps_db) >= 1
            assert len(apis_db) >= 2

            # Verify JobStateMachine persisted COMPLETED directly on the job row
            refreshed_job = await job_repo.get_by_id(job.id)
            assert refreshed_job is not None
            assert refreshed_job.status.value == "completed"
            assert refreshed_job.progress == 100
            assert refreshed_job.files_processed == 2

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


async def test_refresh_token_claim_is_atomic() -> None:
    from datetime import datetime, timedelta, timezone

    from app.api.v1.auth import _revoke_token_jti

    token = str(uuid.uuid4())
    expiry = datetime.now(timezone.utc) + timedelta(hours=1)
    with patch("app.infrastructure.redis.client.get_redis_client", return_value=None):
        claims = await asyncio.gather(*(_revoke_token_jti(token, expiry) for _ in range(10)))
        assert sum(claims) == 1

    class FakeRedis:
        async def set(self, key: str, value: str, *, ex: int, nx: bool) -> bool:
            assert key.startswith("revoked_jti:") and value == "1"
            assert 0 < ex <= 3600 and nx
            return False

    with patch("app.infrastructure.redis.client.get_redis_client", return_value=FakeRedis()):
        assert not await _revoke_token_jti(str(uuid.uuid4()), expiry)


def test_refresh_revocation_logout_and_audit_trail(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)

        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "audit@example.com", "password": "Password123!", "full_name": "Audit User"},
        )
        assert reg.status_code == 200

        login_res = client.post(
            "/api/v1/auth/login",
            json={"email": "audit@example.com", "password": "Password123!"},
        )
        assert login_res.status_code == 200
        tokens = login_res.json()
        access_tok = tokens["access_token"]
        refresh_tok = tokens["refresh_token"]
        for token, expected in [(access_tok, 200), (refresh_tok, 401)]:
            response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
            assert response.status_code == expected
        assert client.post(
            "/api/v1/auth/register",
            json={"email": "new@example.com", "password": "Password123!", "full_name": "   "},
        ).status_code == 422

        # Refresh rotates token; reusing old refresh token fails with 401
        ref1 = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        assert ref1.status_code == 200
        new_refresh = ref1.json()["refresh_token"]

        reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_tok})
        assert reused.status_code == 401

        # Logout revokes new refresh token
        out = client.post("/api/v1/auth/logout", json={"refresh_token": new_refresh})
        assert out.status_code == 200
        assert out.json()["revoked"] is True

        after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
        assert after_logout.status_code == 401

        # Audit log contains auth.register, auth.login, and auth.logout
        audit_res = client.get("/api/v1/audit", headers={"Authorization": f"Bearer {access_tok}"})
        assert audit_res.status_code == 200
        actions = {ev["action"] for ev in audit_res.json()}
        assert {"auth.register", "auth.login", "auth.logout"}.issubset(actions)

        # Unauthenticated audit access rejected with 401
        assert client.get("/api/v1/audit").status_code == 401
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_production_auth_enforcement_on_data_routes(tmp_path):
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        client = _create_client_with_db(session_factory)
        # In development mode, local browsing works without Bearer header
        assert client.get("/api/v1/repositories").status_code == 200

        # In production mode, data routes require a valid Bearer JWT
        with patch.object(settings, "app_env", "production"):
            assert client.get("/api/v1/repositories").status_code == 401
            assert client.post(f"/api/v1/repositories/{uuid.uuid4()}/query", json={"query": "hi"}).status_code == 401
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
