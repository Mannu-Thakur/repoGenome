import asyncio
import json
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.ai.citations.builder import CitationBuilder
from app.ai.planner.intent_classifier import IntentClassifier
from app.ai.planner.models import GraphTraversalParams, IntentClassification, QueryType
from app.ai.retrieval.code_retriever import CodeRetriever
from app.ai.retrieval.graph_retriever import GraphRetriever
from app.ai.validation.claim_validator import ClaimValidator
from app.analysis.database_analysis.models import DatabaseEntityData
from app.application.services.ai_service import AIService
from app.application.services.architecture_service import ArchitectureService
from app.core.config import settings
from app.core.dependencies import get_current_active_user
from app.core.exceptions import ConfigurationError, LLMProviderError
from app.core.security import create_access_token
from app.domain.enums import LanguageCode, SymbolType
from app.domain.models import (
    ApiKey,
    ChatMessage,
    ChatSession,
    DatabaseEntity,
    Dependency,
    EventChannel,
    FileRecord,
    QueryRecord,
    Repository,
    RepositoryVersion,
    Symbol,
    User,
)
from app.infrastructure.llm.base import Message
from app.infrastructure.llm.providers.anthropic_provider import AnthropicProvider
from app.infrastructure.llm.providers.groq_provider import GroqProvider
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.repositories.risk_repository import RiskRepository
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage
from app.workers.pipelines.state_machine import JobStateMachine


def _make_isolated_db(tmp_path: Path):
    db_file = tmp_path / "test_phase4.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)

    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init())
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def test_anthropic_structured_generate_parses_tool_use_and_json_fallback():
    provider = object.__new__(AnthropicProvider)
    provider._model = "claude-test"
    provider._client = MagicMock()
    tool_block = SimpleNamespace(
        type="tool_use",
        input={"query_type": "IMPACT", "symbols": ["OrderService"], "files": ["orders.py"], "apis": ["/api/orders"]},
    )
    provider._client.messages.create = AsyncMock(return_value=SimpleNamespace(content=[tool_block]))

    result = asyncio.run(
        provider.structured_generate(
            [Message(role="system", content="Classify"), Message(role="user", content="impact of OrderService")],
            IntentClassification,
        )
    )
    assert isinstance(result, IntentClassification)
    assert result.query_type == QueryType.IMPACT
    assert result.symbols == ["OrderService"]

    # Empty response raises LLMProviderError
    provider._client.messages.create = AsyncMock(return_value=SimpleNamespace(content=[]))
    with pytest.raises(LLMProviderError):
        asyncio.run(provider.structured_generate([Message(role="user", content="hi")], IntentClassification))


def test_groq_structured_generate_parses_json_mode():
    provider = object.__new__(GroqProvider)
    provider._model = "llama-test"
    provider._client = MagicMock()
    payload = json.dumps(
        {"query_type": "RISK", "symbols": ["BillingEngine"], "files": [], "apis": []}
    )
    fake_resp = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=payload))]
    )
    provider._client.chat.completions.create = AsyncMock(return_value=fake_resp)

    result = asyncio.run(
        provider.structured_generate(
            [Message(role="user", content="risks in BillingEngine")],
            IntentClassification,
        )
    )
    assert isinstance(result, IntentClassification)
    assert result.query_type == QueryType.RISK
    assert result.symbols == ["BillingEngine"]

    # Malformed JSON raises LLMProviderError
    bad_resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="not-json"))])
    provider._client.chat.completions.create = AsyncMock(return_value=bad_resp)
    with pytest.raises(LLMProviderError):
        asyncio.run(provider.structured_generate([Message(role="user", content="bad")], IntentClassification))


def test_intent_classifier_uses_structured_generate_and_dynamic_heuristics():
    fake_llm = MagicMock()
    fake_llm.structured_generate = AsyncMock(
        return_value=IntentClassification(query_type=QueryType.DEPENDENCY, symbols=["PaymentService"])
    )
    res = asyncio.run(IntentClassifier(llm_provider=fake_llm).classify("deps for PaymentService"))
    assert res.query_type == QueryType.DEPENDENCY
    assert res.symbols == ["PaymentService"]
    fake_llm.structured_generate.assert_awaited_once()

    # Heuristic fallback no longer hardcodes AuthService
    heuristic = asyncio.run(
        IntentClassifier(llm_provider=None).classify(
            "What is the blast radius of auth login flow in `src/login.py` calling verify_token()?"
        )
    )
    assert heuristic.query_type == QueryType.IMPACT
    assert "AuthService" not in heuristic.symbols
    assert "src/login.py" in heuristic.files
    assert "verify_token" in heuristic.symbols


def test_claim_validator_filters_stopwords_batches_neo4j_and_falls_back_to_db(tmp_path):
    engine, session_factory = _make_isolated_db(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="claim-repo")
            ver = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="abc")
            f = FileRecord(
                id=uuid.uuid4(),
                repository_version_id=ver.id,
                path="src/orders.py",
                language=LanguageCode.PYTHON,
                lines=20,
                size_bytes=200,
                content_hash="h1",
            )
            s = Symbol(
                id=uuid.uuid4(),
                repository_version_id=ver.id,
                file_id=f.id,
                name="OrderService",
                qualified_name="OrderService",
                symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON,
                start_line=1,
                end_line=10,
                start_column=0,
                end_column=0,
                complexity=2,
                content_hash="h1",
            )
            session.add_all([repo, ver, f, s])
            await session.commit()

            # Batched Neo4j path (single query)
            fake_driver = MagicMock()
            fake_driver.execute_query = AsyncMock(return_value=([{"name": "OrderService"}], None, None))
            neo_validator = ClaimValidator(neo4j_driver=fake_driver, repository_version_id=ver.id)
            ok, unverified = await neo_validator.validate(
                "The Summary shows OrderService calls GhostHelper()."
            )
            assert not ok
            assert "GhostHelper" in unverified
            assert "OrderService" not in unverified
            assert "The" not in unverified and "Summary" not in unverified
            assert fake_driver.execute_query.await_count == 1
            query_sql, params = fake_driver.execute_query.call_args.args
            assert "UNWIND $names AS name" in query_sql
            assert params["version_id"] == str(ver.id)

            # DB fallback when Neo4j is absent
            db_validator = ClaimValidator(session=session, repository_version_id=ver.id)
            ok_db, unverified_db = await db_validator.validate(
                "OrderService handles orders while MissingService() fails."
            )
            assert not ok_db
            assert unverified_db == ["MissingService"]

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_citation_builder_extracts_real_snippet_without_placeholder():
    answer = "Order validation lives here [src/orders.py:10-24] before charging the card."
    citations = CitationBuilder().build_citations(answer)
    assert len(citations) == 1
    ev = citations[0].evidence[0]
    assert ev.file_path == "src/orders.py"
    assert ev.line_start == 10
    assert ev.line_end == 24
    assert "<extracted_from_answer>" not in ev.content_snippet
    assert "Order validation lives here" in ev.content_snippet

    # Prefers matching code snippet when provided
    citations_with_code = CitationBuilder().build_citations(
        answer,
        code_snippets=[{"file_path": "src/orders.py", "line_start": 10, "content": "def validate_order(): ..."}],
    )
    assert citations_with_code[0].evidence[0].content_snippet == "def validate_order(): ..."


def test_ai_service_and_code_retriever_scope_by_repository_version(tmp_path):
    engine, session_factory = _make_isolated_db(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo_a = Repository(id=uuid.uuid4(), name="repo-a")
            ver_a = RepositoryVersion(id=uuid.uuid4(), repository_id=repo_a.id, commit_sha="a1")
            file_a = FileRecord(
                id=uuid.uuid4(), repository_version_id=ver_a.id, path="a/service.py",
                language=LanguageCode.PYTHON, lines=10, size_bytes=100, content_hash="ha",
            )
            sym_a = Symbol(
                id=uuid.uuid4(), repository_version_id=ver_a.id, file_id=file_a.id,
                name="SharedService", qualified_name="a.SharedService", symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON, start_line=1, end_line=10, start_column=0, end_column=0,
                complexity=1, content_hash="ha",
            )

            repo_b = Repository(id=uuid.uuid4(), name="repo-b")
            ver_b = RepositoryVersion(id=uuid.uuid4(), repository_id=repo_b.id, commit_sha="b1")
            file_b = FileRecord(
                id=uuid.uuid4(), repository_version_id=ver_b.id, path="b/secret.py",
                language=LanguageCode.PYTHON, lines=10, size_bytes=100, content_hash="hb",
            )
            sym_b = Symbol(
                id=uuid.uuid4(), repository_version_id=ver_b.id, file_id=file_b.id,
                name="SharedService", qualified_name="b.SharedService", symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON, start_line=1, end_line=10, start_column=0, end_column=0,
                complexity=1, content_hash="hb",
            )
            session.add_all([repo_a, ver_a, file_a, sym_a, repo_b, ver_b, file_b, sym_b])
            await session.commit()

            snippets = await CodeRetriever(session).retrieve_code(
                ["SharedService"], ["secret.py"], repository_version_id=ver_a.id
            )
            assert [s["file_path"] for s in snippets] == ["a/service.py"]

            # AIService returns empty citations (no fake repository_service.py citation) when nothing matches
            empty_repo = Repository(id=uuid.uuid4(), name="empty-repo")
            session.add(empty_repo)
            await session.commit()
            resp = await AIService(session=session).process_query("unrelated xyzzy query", empty_repo.id)
            assert resp.citations == []
            service = AIService(session=session)
            for query in ("SharedService", "security risks", "show models"):
                empty = await service.process_query(query, empty_repo.id)
                assert empty.citations == [] and empty.confidence == 0
                assert "No published index" in empty.answer
            current = await service._generate_smart_ast_response("SharedService", repo_a.id)
            assert [c["sourcePath"] for c in current.citations] == ["a/service.py"]
            missing = await service._generate_smart_ast_response("database schema", repo_a.id)
            assert not missing.citations and "No matches" in missing.answer

            # GraphRetriever scopes by version_id when provided
            captured = {}

            async def _fake_run(query, params):
                captured["query"] = query
                captured["params"] = params

                async def _gen():
                    yield {"nodes": [], "rels": []}

                return _gen()

            fake_sess = MagicMock()
            fake_sess.run = AsyncMock(side_effect=_fake_run)
            fake_sess.__aenter__ = AsyncMock(return_value=fake_sess)
            fake_sess.__aexit__ = AsyncMock(return_value=None)
            fake_drv = MagicMock()
            fake_drv.session.return_value = fake_sess
            await GraphRetriever(fake_drv).retrieve_paths(
                ["SharedService"], GraphTraversalParams(max_depth=2), repository_version_id=str(ver_a.id)
            )
            assert "repository_version_id = $version_id" in captured["query"]
            assert captured["params"]["version_id"] == str(ver_a.id)

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_graph_build_creates_neo4j_files_first_and_persists_db_and_events(tmp_path):
    engine, session_factory = _make_isolated_db(tmp_path)
    call_order: list[str] = []

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="graph-sync")
            ver = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="g1")
            f = FileRecord(
                id=uuid.uuid4(), repository_version_id=ver.id, path="app/models.py",
                language=LanguageCode.PYTHON, lines=12, size_bytes=120, content_hash="h",
            )
            s_id = uuid.uuid4()
            sym = Symbol(
                id=s_id, repository_version_id=ver.id, file_id=f.id, name="OrderModel",
                qualified_name="OrderModel", symbol_type=SymbolType.CLASS, language=LanguageCode.PYTHON,
                start_line=1, end_line=12, start_column=0, end_column=0, complexity=2, content_hash="h",
            )
            session.add_all([repo, ver, f, sym])
            await session.flush()

            async def _fake_session_run(query, params=None):
                if "MERGE (file:File" in query:
                    call_order.append("files")
                elif "MERGE (sym:Symbol" in query:
                    call_order.append("symbols")
                elif "MERGE (r:Repository" in query:
                    call_order.append("repo")
                res = MagicMock()
                res.single = AsyncMock(return_value={"created": 1})
                return res

            fake_sess = MagicMock()
            fake_sess.run = AsyncMock(side_effect=_fake_session_run)
            fake_sess.__aenter__ = AsyncMock(return_value=fake_sess)
            fake_sess.__aexit__ = AsyncMock(return_value=None)
            fake_drv = MagicMock()
            fake_drv.session.return_value = fake_sess

            ctx = PipelineContext(
                job_id="job-g1",
                repository_version_id=str(ver.id),
                data={
                    "repository_id": str(repo.id),
                    "db_session": session,
                    "neo4j_driver": fake_drv,
                    "files": ["app/models.py"],
                    "symbols": [
                        {
                            "id": s_id,
                            "name": "OrderModel",
                            "qualified_name": "OrderModel",
                            "file_path": "app/models.py",
                        }
                    ],
                    "calls": [],
                    "apis": [],
                    "database": [
                        DatabaseEntityData(
                            entity_id=uuid.uuid4(),
                            name="OrderModel",
                            table_name="orders",
                            file_path="app/models.py",
                            line_number=1,
                            columns=["id"],
                            framework="sqlalchemy",
                        )
                    ],
                    "events": [{"file_path": "app/events.py", "line_number": 5, "channel": "order.created"}],
                },
            )
            result = await GraphBuildStage().execute(ctx)
            assert result.success
            assert call_order.index("files") < call_order.index("symbols")

            db_ents = list((await session.execute(select(DatabaseEntity))).scalars().all())
            ev_chans = list((await session.execute(select(EventChannel))).scalars().all())
            assert [e.name for e in db_ents] == ["orders"]
            assert [c.name for c in ev_chans] == ["order.created"]

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_risk_analysis_uses_symbol_names_and_test_presence_and_sqlite_upsert(tmp_path):
    import networkx as nx

    engine, session_factory = _make_isolated_db(tmp_path)

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="risk-repo")
            ver = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="r1")
            session.add_all([repo, ver])
            await session.flush()

            sym_a = uuid.uuid4()
            sym_b = uuid.uuid4()
            g = nx.DiGraph()
            g.add_edge(str(sym_a), str(sym_b))
            g.add_edge(str(sym_b), str(sym_a))
            ctx = PipelineContext(
                job_id="risk-job",
                repository_version_id=str(ver.id),
                data={
                    "db_session": session,
                    "graph": g,
                    "files": ["src/alpha.py", "src/beta.py"],
                    "symbols": [
                        {"id": sym_a, "name": "AlphaSvc", "file_path": "src/alpha.py", "complexity": 25},
                        {"id": sym_b, "name": "BetaSvc", "file_path": "src/beta.py", "complexity": 25},
                    ],
                },
            )
            await RiskAnalysisStage().execute(ctx)
            findings = ctx.data["risks"]
            assert findings
            assert all(f["target_name"] != str(sym_a) and f["target_name"] != str(sym_b) for f in findings)
            assert any(f["target_name"] == "AlphaSvc" for f in findings)

            inserted = await RiskRepository(session).bulk_upsert(
                [
                    {
                        "id": uuid.uuid4(),
                        "repository_version_id": ver.id,
                        "finding_type": findings[0]["finding_type"],
                        "severity": findings[0]["severity"],
                        "score": 50.0,
                        "target_type": "SYMBOL",
                        "target_id": "src/alpha.py",
                        "target_name": "AlphaSvc",
                        "description": "Upserted finding",
                        "explanation": "Upserted explanation",
                    }
                ]
            )
            assert inserted == 1

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_websocket_receives_live_job_progress_from_state_machine(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "app_env", "development")
    repo_id = f"repo-{uuid.uuid4().hex[:8]}"
    client = TestClient(app)
    with client.websocket_connect(f"/api/v1/ws/repositories/{repo_id}") as ws:
        assert ws.receive_json() == {"type": "repo_ws_connected", "repository_id": repo_id}

        asyncio.run(
            JobStateMachine().transition(
                job_id="not-a-uuid-job",
                new_status="PARSING",
                progress=42,
                message="Parsing AST",
                repository_id=repo_id,
            )
        )
        evt = ws.receive_json()
        assert evt["type"] == "job_progress"
        assert evt["repository_id"] == repo_id
        assert evt["progress"] == 42
        assert evt["step"] == "Parsing AST"


def test_chat_persistence_architecture_api_metrics_ready_and_users_errors(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    engine, session_factory = _make_isolated_db(tmp_path)
    test_user_id = uuid.uuid4()
    repo_id = uuid.uuid4()
    ver_id = uuid.uuid4()
    other_key_id = uuid.uuid4()

    async def _seed():
        async with session_factory() as session:
            user = User(
                id=test_user_id,
                email="phase4@example.com",
                full_name="Phase Four",
                hashed_password="hash",
                is_active=True,
            )
            repo = Repository(id=repo_id, name="arch-repo")
            ver = RepositoryVersion(id=ver_id, repository_id=repo.id, commit_sha="a1")
            f_domain = FileRecord(
                id=uuid.uuid4(), repository_version_id=ver.id, path="app/domain/order.py",
                language=LanguageCode.PYTHON, lines=20, size_bytes=200, content_hash="h1",
            )
            f_api = FileRecord(
                id=uuid.uuid4(), repository_version_id=ver.id, path="app/api/orders.py",
                language=LanguageCode.PYTHON, lines=20, size_bytes=200, content_hash="h2",
            )
            sym_domain = Symbol(
                id=uuid.uuid4(), repository_version_id=ver.id, file_id=f_domain.id,
                name="OrderEntity", qualified_name="OrderEntity", symbol_type=SymbolType.CLASS,
                language=LanguageCode.PYTHON, start_line=1, end_line=20, start_column=0, end_column=0,
                complexity=2, content_hash="h1",
            )
            sym_api = Symbol(
                id=uuid.uuid4(), repository_version_id=ver.id, file_id=f_api.id,
                name="OrdersHandler", qualified_name="OrdersHandler", symbol_type=SymbolType.FUNCTION,
                language=LanguageCode.PYTHON, start_line=1, end_line=20, start_column=0, end_column=0,
                complexity=2, content_hash="h2",
            )
            # Intentional domain -> api violation for layer-check
            dep = Dependency(
                id=uuid.uuid4(),
                repository_version_id=ver.id,
                source_symbol_id=sym_domain.id,
                target_symbol_id=sym_api.id,
                relationship_type="CALLS",
            )
            session.add_all([user, repo, ver, f_domain, f_api, sym_domain, sym_api, dep])
            await session.commit()
            return user

    seeded_user = asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    async def _override_user():
        return seeded_user

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_active_user] = _override_user
    token = create_access_token(str(seeded_user.id))
    headers = {"Authorization": f"Bearer {token}"}

    # Override require_auth_in_production to return seeded user from same isolated DB via get_db
    client = TestClient(app)
    try:
        # Unknown session without repo_id -> 404 (no fabricated UUID)
        missing = client.post(f"/api/v1/chat/sessions/{uuid.uuid4()}/messages", json={"message": "hello"})
        assert missing.status_code == 404

        # Create authenticated session, send message, read persisted history
        sess_res = client.post(f"/api/v1/repositories/{repo_id}/chat/sessions", headers=headers)
        assert sess_res.status_code == 200
        sid = sess_res.json()["session_id"]

        list_res = client.get(f"/api/v1/repositories/{repo_id}/chat/sessions", headers=headers)
        assert list_res.status_code == 200
        assert any(item["session_id"] == sid for item in list_res.json())

        msg_res = client.post(
            f"/api/v1/chat/sessions/{sid}/messages",
            json={"message": "Explain OrderEntity architecture"},
            headers=headers,
        )
        assert msg_res.status_code == 200

        hist_res = client.get(f"/api/v1/chat/sessions/{sid}/messages", headers=headers)
        assert hist_res.status_code == 200
        hist = hist_res.json()
        assert len(hist) == 2
        assert hist[0]["created_at"] < hist[1]["created_at"]
        assert hist[0]["role"] == "user"
        assert hist[1]["role"] == "assistant"
        recent = client.get(f"/api/v1/chat/sessions/{sid}/messages?limit=1", headers=headers)
        assert recent.json() == hist[-1:]

        # Architecture metrics, smells, and layer-check endpoints
        m_res = client.get(f"/api/v1/repositories/{repo_id}/architecture/metrics")
        assert m_res.status_code == 200
        assert m_res.json()["node_count"] == 2
        assert m_res.json()["edge_count"] == 1

        s_res = client.get(f"/api/v1/repositories/{repo_id}/architecture/smells")
        assert s_res.status_code == 200
        assert s_res.json()["total"] >= 1

        l_res = client.post(f"/api/v1/repositories/{repo_id}/architecture/layer-check", json={})
        assert l_res.status_code == 200
        assert l_res.json()["total_violations"] == 1
        assert l_res.json()["violations"][0]["source_layer"] == "domain"
        assert l_res.json()["violations"][0]["target_layer"] == "api"

        # Prometheus /metrics endpoint
        prom = client.get("/metrics")
        assert prom.status_code == 200

        # /api/v1/health/ready returns 503 when DB check fails
        import app.api.v1.health as health_mod

        monkeypatch.setattr(health_mod, "check_db_health", AsyncMock(return_value=(False, -1.0)))
        ready_res = client.get("/api/v1/health/ready")
        assert ready_res.status_code == 503
        assert ready_res.json()["status"] == "degraded"

        # Users revoke_api_key returns 422 for invalid UUID and 404 for unknown key
        assert client.delete("/api/v1/users/me/api-keys/not-a-uuid").status_code == 422
        assert client.delete(f"/api/v1/users/me/api-keys/{other_key_id}").status_code == 404

        # Production secret validator rejects insecure defaults
        monkeypatch.setattr(settings, "app_env", "production")
        monkeypatch.setattr(settings.security, "secret_key", "super-secret-key-change-me")
        with pytest.raises(ConfigurationError):
            settings.validate_production_secrets()

        # Verify QueryRecord and ChatSession/ChatMessage were actually saved
        async def _verify_rows():
            async with session_factory() as session:
                assert len((await session.execute(select(ChatSession))).scalars().all()) == 1
                assert len((await session.execute(select(ChatMessage))).scalars().all()) == 2
                assert len((await session.execute(select(QueryRecord))).scalars().all()) == 1

        asyncio.run(_verify_rows())
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())
