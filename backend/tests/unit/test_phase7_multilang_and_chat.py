import asyncio
import importlib.util
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.security import create_access_token
from app.domain.enums import SymbolType
from app.domain.models import ChatMessage, ChatSession, Repository, User
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.call_analysis import CallAnalysisStage
from app.workers.pipelines.stages.import_analysis import ImportAnalysisStage


def test_alembic_002_migration_chain_and_metadata():
    mig_path = Path(__file__).resolve().parents[2] / "migrations" / "versions" / "002_chat_session_repository_id.py"
    spec = importlib.util.spec_from_file_location("mig_002", mig_path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.revision == "002_chat_session_repository_id"
    assert mod.down_revision == "001_initial_schema"
    assert callable(mod.upgrade) and callable(mod.downgrade)
    assert "repository_id" in ChatSession.__table__.columns


def test_chat_session_dedicated_repo_id_legacy_fallback_rename_and_delete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "phase7_chat.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    user_a = uuid.uuid4()
    user_b = uuid.uuid4()
    repo_id = uuid.uuid4()
    legacy_sid = uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                User(id=user_a, email="pa@example.com", full_name="A", hashed_password="h", is_active=True),
                User(id=user_b, email="pb@example.com", full_name="B", hashed_password="h", is_active=True),
                Repository(id=repo_id, name="chat-repo"),
                ChatSession(id=legacy_sid, user_id=user_a, repository_id=None, title=f"repogenome_repo_id:{repo_id}|Legacy"),
                ChatMessage(id=uuid.uuid4(), session_id=legacy_sid, role="user", content="hi"),
            ])
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    headers_a = {"Authorization": f"Bearer {create_access_token(str(user_a))}"}
    headers_b = {"Authorization": f"Bearer {create_access_token(str(user_b))}"}

    try:
        # New session writes dedicated repository_id and clean title
        created = client.post(f"/api/v1/repositories/{repo_id}/chat/sessions", headers=headers_a)
        assert created.status_code == 200
        new_sid = uuid.UUID(created.json()["session_id"])
        assert created.json()["title"] == "Architecture Chat"

        async def _check_row():
            async with session_factory() as session:
                row = (await session.execute(select(ChatSession).where(ChatSession.id == new_sid))).scalar_one()
                assert row.repository_id == repo_id
                assert row.title == "Architecture Chat"
        asyncio.run(_check_row())

        # Listing returns both new dedicated-column session and legacy prefix session
        listed = client.get(f"/api/v1/repositories/{repo_id}/chat/sessions", headers=headers_a)
        assert listed.status_code == 200
        ids = {item["session_id"] for item in listed.json()}
        assert str(new_sid) in ids
        assert str(legacy_sid) in ids

        # Persisted sessions cannot become guest sessions after sign-out.
        guest = client.get(f"/api/v1/repositories/{repo_id}/chat/sessions")
        assert guest.status_code == 200
        assert str(new_sid) not in {row["session_id"] for row in guest.json()}
        path = f"/api/v1/chat/sessions/{new_sid}"
        assert client.get(f"{path}/messages").status_code == 403
        assert client.post(f"{path}/messages", json={"message": "hello"}).status_code == 403
        assert client.patch(path, json={"title": "Guest"}).status_code == 403
        assert client.delete(path).status_code == 403

        # Cross-user PATCH/DELETE denied
        assert client.patch(f"/api/v1/chat/sessions/{new_sid}", json={"title": "Hacked"}, headers=headers_b).status_code == 403
        assert client.delete(f"/api/v1/chat/sessions/{new_sid}", headers=headers_b).status_code == 403

        # Owner rename succeeds
        renamed = client.patch(f"/api/v1/chat/sessions/{legacy_sid}", json={"title": "Renamed Legacy"}, headers=headers_a)
        assert renamed.status_code == 200
        assert renamed.json()["title"] == "Renamed Legacy"

        # Owner delete cascades messages
        deleted = client.delete(f"/api/v1/chat/sessions/{legacy_sid}", headers=headers_a)
        assert deleted.status_code == 200
        assert client.get(f"/api/v1/chat/sessions/{legacy_sid}/messages", headers=headers_a).status_code == 404
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_import_analysis_covers_all_six_languages_and_prefers_ast():
    ast_imp = SimpleNamespace(
        target_module="ast_pkg.mod",
        imported_symbols=["AstSym"],
        location=SimpleNamespace(start_point=(0, 0)),
    )
    ctx = PipelineContext(
        job_id="imp-job",
        data={
            "ast": {"src/ast_file.py": SimpleNamespace(imports=[ast_imp])},
            "file_sources": {
                "src/ast_file.py": "import ignored_mod\n",
                "src/app.py": "from core.db import get_db\n",
                "src/index.ts": "import { foo } from './foo';\nconst bar = require('./bar');\n",
                "src/Main.java": "import static com.acme.Util.run;\nimport com.acme.Service;\n",
                "src/server.go": 'import "fmt"\nimport (\n    "net/http"\n    alias "github.com/acme/pkg"\n)\n',
                "src/engine.cpp": '#include "engine.h"\n#include <vector>\n',
            },
        },
    )
    res = asyncio.run(ImportAnalysisStage().execute(ctx))
    assert res.success
    by_file: dict[str, set[str]] = {}
    for item in ctx.data["imports"]:
        by_file.setdefault(item["source_file"], set()).add(item["module"])

    assert by_file["src/ast_file.py"] == {"ast_pkg.mod"}
    assert "core.db" in by_file["src/app.py"]
    assert {"./foo", "./bar"}.issubset(by_file["src/index.ts"])
    assert {"com.acme.Util.run", "com.acme.Service"}.issubset(by_file["src/Main.java"])
    assert {"fmt", "net/http", "github.com/acme/pkg"}.issubset(by_file["src/server.go"])
    assert {"engine.h", "vector"}.issubset(by_file["src/engine.cpp"])


def test_call_analysis_extracts_multilanguage_calls_via_ast_and_fallback():
    s_ts_ctrl = uuid.uuid4()
    s_ts_svc = uuid.uuid4()
    s_java_ctrl = uuid.uuid4()
    s_java_svc = uuid.uuid4()
    s_go_handler = uuid.uuid4()
    s_go_helper = uuid.uuid4()
    s_cpp_main = uuid.uuid4()
    s_cpp_exec = uuid.uuid4()

    # TS uses AST calls; Java, Go, and C++ exercise regex comment-aware fallback
    ts_call = SimpleNamespace(
        callee_name="this.processOrder",
        location=SimpleNamespace(start_point=(2, 4)),
    )
    ctx = PipelineContext(
        job_id="call-job",
        data={
            "ast": {"ctrl.ts": SimpleNamespace(calls=[ts_call])},
            "file_sources": {
                "ctrl.ts": "class Controller { handleOrder() {\n  // ast call at line 3\n  this.processOrder();\n}\nprocessOrder() {} }\n",
                "App.java": "class App {\n  void runApp() {\n    // saveItem() in comment ignored\n    service.saveItem();\n  }\n  void saveItem() {}\n}\n",
                "srv.go": "func ServeHTTP() {\n  /* loadCfg() */\n  pkg.loadCfg()\n}\nfunc loadCfg() {}\n",
                "main.cpp": "void start() {\n  runner->executeTask();\n}\nvoid executeTask() {}\n",
            },
            "symbols": [
                {"id": s_ts_ctrl, "name": "handleOrder", "qualified_name": "Controller.handleOrder", "symbol_type": SymbolType.METHOD, "file_path": "ctrl.ts", "start_line": 1, "end_line": 4},
                {"id": s_ts_svc, "name": "processOrder", "qualified_name": "Controller.processOrder", "symbol_type": SymbolType.METHOD, "file_path": "ctrl.ts", "start_line": 5, "end_line": 5},
                {"id": s_java_ctrl, "name": "runApp", "symbol_type": SymbolType.METHOD, "file_path": "App.java", "start_line": 2, "end_line": 5},
                {"id": s_java_svc, "name": "saveItem", "symbol_type": SymbolType.METHOD, "file_path": "App.java", "start_line": 6, "end_line": 6},
                {"id": s_go_handler, "name": "ServeHTTP", "symbol_type": SymbolType.FUNCTION, "file_path": "srv.go", "start_line": 1, "end_line": 4},
                {"id": s_go_helper, "name": "loadCfg", "symbol_type": SymbolType.FUNCTION, "file_path": "srv.go", "start_line": 5, "end_line": 5},
                {"id": s_cpp_main, "name": "start", "symbol_type": SymbolType.FUNCTION, "file_path": "main.cpp", "start_line": 1, "end_line": 3},
                {"id": s_cpp_exec, "name": "executeTask", "symbol_type": SymbolType.FUNCTION, "file_path": "main.cpp", "start_line": 4, "end_line": 4},
            ],
        },
    )
    res = asyncio.run(CallAnalysisStage().execute(ctx))
    assert res.success
    edges = {(c["caller_id"], c["callee_id"]) for c in ctx.data["calls"]}
    assert (s_ts_ctrl, s_ts_svc) in edges
    assert (s_java_ctrl, s_java_svc) in edges
    assert (s_go_handler, s_go_helper) in edges
    assert (s_cpp_main, s_cpp_exec) in edges
