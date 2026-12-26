import ast
import asyncio
import uuid
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.ai.planner.models import GraphTraversalParams
from app.ai.retrieval.context_builder import ContextBuilder
from app.ai.retrieval.graph_retriever import GraphRetriever
from app.ai.retrieval.vector_retriever import VectorRetriever
from app.domain.models import EmbeddingReference, FileRecord, Repository, RepositoryVersion, Symbol
from app.infrastructure.postgres.base import Base
from app.workers.pipelines.incremental import IncrementalPipeline
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.embedding import EmbeddingStage


def _make_isolated_session_factory(tmp_path: Path):
    db_file = tmp_path / "test_phase3.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)

    async def _init():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(_init())
    return engine, async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


def test_context_builder_enforces_token_budget():
    builder = ContextBuilder(max_tokens=400)
    big_code = [{"file": f"f{i}.py", "content": "x" * 200} for i in range(20)]
    big_graph = [{"source": f"Node{i}", "target": f"Node{i+1}", "note": "y" * 100} for i in range(20)]
    ctx = asyncio.run(builder.build(big_graph, big_code, [], []))
    assert 0 < len(ctx.code_snippets) < len(big_code)
    assert 0 < len(ctx.graph_data) < len(big_graph)


def test_graph_retriever_uses_async_session_and_clamps_depth():
    captured_query = {}

    async def _fake_run(query, params):
        captured_query["query"] = query
        captured_query["params"] = params

        async def _gen():
            yield {"nodes": [{"name": "AuthService"}], "rels": ["CALLS"]}

        return _gen()

    fake_session = MagicMock()
    fake_session.run = AsyncMock(side_effect=_fake_run)
    fake_session.__aenter__ = AsyncMock(return_value=fake_session)
    fake_session.__aexit__ = AsyncMock(return_value=None)

    fake_driver = MagicMock()
    fake_driver.session.return_value = fake_session

    retriever = GraphRetriever(neo4j_driver=fake_driver)
    results = asyncio.run(retriever.retrieve_paths(["AuthService"], GraphTraversalParams(max_depth=99)))
    assert len(results) == 1
    assert "*1..5]" in captured_query["query"]
    assert captured_query["params"] == {"symbols": ["AuthService"]}


def test_vector_retriever_sqlite_safe_and_postgres_cast(tmp_path):
    # SQLite: returns [] gracefully without syntax error
    engine, session_factory = _make_isolated_session_factory(tmp_path)
    try:
        async def _run_sqlite():
            async with session_factory() as session:
                res = await VectorRetriever(session).retrieve_similar_chunks([0.1, 0.2], top_k=3)
                assert res == []

        asyncio.run(_run_sqlite())
    finally:
        asyncio.run(engine.dispose())

    # PostgreSQL mock dialect: uses CAST(:embedding AS vector) and version filter
    pg_session = MagicMock()
    pg_session.get_bind.return_value.dialect.name = "postgresql"
    fake_result = MagicMock()
    fake_result.fetchall.return_value = [("id-1", "src/a.py", "def a(): pass", 0.91)]
    pg_session.execute = AsyncMock(return_value=fake_result)

    ver_id = uuid.uuid4()
    rows = asyncio.run(
        VectorRetriever(pg_session).retrieve_similar_chunks([0.1, 0.2, 0.3], top_k=4, repository_version_id=ver_id)
    )
    assert len(rows) == 1
    assert rows[0]["file_path"] == "src/a.py"
    sql_text = str(pg_session.execute.call_args.args[0])
    assert "CAST(:embedding AS vector)" in sql_text
    assert "repository_version_id" in sql_text


def test_embedding_stage_and_incremental_pipeline_persist_refs(tmp_path):
    workspace = tmp_path / "inc_repo"
    workspace.mkdir()
    (workspace / "changed.py").write_text("def a():\n    return b()\n\ndef b():\n    return 1\n", encoding="utf-8")
    (workspace / "unchanged.py").write_text("def ignore_me():\n    return 0\n", encoding="utf-8")

    engine, session_factory = _make_isolated_session_factory(tmp_path)
    fake_provider = MagicMock()
    fake_provider.embed_batch = AsyncMock(return_value=[[0.1, 0.2], [0.3, 0.4]])

    async def _run():
        async with session_factory() as session:
            repo = Repository(id=uuid.uuid4(), name="inc-repo")
            version = RepositoryVersion(id=uuid.uuid4(), repository_id=repo.id, commit_sha="def456")
            session.add_all([repo, version])
            await session.flush()

            payload = {"id": "inc-job-1", "commits": [{"added": ["changed.py"], "modified": []}]}
            ctx = await IncrementalPipeline().execute(
                payload=payload,
                workspace_path=str(workspace),
                repository_id=str(repo.id),
                repository_version_id=str(version.id),
                db_session=session,
            )

            assert ctx.data["files"] == ["changed.py"]
            files_db = list((await session.execute(select(FileRecord).where(FileRecord.repository_version_id == version.id))).scalars().all())
            syms_db = list((await session.execute(select(Symbol).where(Symbol.repository_version_id == version.id))).scalars().all())
            refs_db = list((await session.execute(select(EmbeddingReference).where(EmbeddingReference.repository_version_id == version.id))).scalars().all())
            assert [f.path for f in files_db] == ["changed.py"]
            assert len(syms_db) == 2
            assert len(refs_db) == 2

            # Direct provider invocation path on EmbeddingStage
            emb_ctx = PipelineContext(
                job_id="emb-direct",
                repository_version_id=str(version.id),
                data={
                    "db_session": session,
                    "file_sources": ctx.data["file_sources"],
                    "symbols": ctx.data["symbols"],
                    "embedding_provider": fake_provider,
                },
            )
            await EmbeddingStage().execute(emb_ctx)
            assert emb_ctx.data["vectors_generated"] == 2
            fake_provider.embed_batch.assert_awaited_once()

    try:
        asyncio.run(_run())
    finally:
        asyncio.run(engine.dispose())


def test_alembic_initial_migration_matches_orm_models():
    versions_dir = Path(__file__).resolve().parents[2] / "migrations" / "versions"
    migration_files = sorted(versions_dir.glob("*.py"))
    assert migration_files, "Expected Alembic migration files"

    migrated_tables: dict[str, set[str]] = {}
    dropped_tables: set[str] = set()
    dropped_columns: set[tuple[str, str]] = set()

    for migration_path in migration_files:
        tree = ast.parse(migration_path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "create_table" and node.args and isinstance(node.args[0], ast.Constant):
                    table_name = node.args[0].value
                    cols = migrated_tables.setdefault(table_name, set())
                    for arg in node.args[1:]:
                        if (
                            isinstance(arg, ast.Call)
                            and isinstance(arg.func, ast.Attribute)
                            and arg.func.attr == "Column"
                            and arg.args
                            and isinstance(arg.args[0], ast.Constant)
                        ):
                            cols.add(arg.args[0].value)
                elif node.func.attr == "add_column" and len(node.args) >= 2 and isinstance(node.args[0], ast.Constant):
                    table_name = node.args[0].value
                    col_arg = node.args[1]
                    if (
                        isinstance(col_arg, ast.Call)
                        and isinstance(col_arg.func, ast.Attribute)
                        and col_arg.func.attr == "Column"
                        and col_arg.args
                        and isinstance(col_arg.args[0], ast.Constant)
                    ):
                        migrated_tables.setdefault(table_name, set()).add(col_arg.args[0].value)
                elif node.func.attr == "drop_table" and node.args and isinstance(node.args[0], ast.Constant):
                    dropped_tables.add(node.args[0].value)
                elif node.func.attr == "drop_column" and len(node.args) >= 2:
                    if isinstance(node.args[0], ast.Constant) and isinstance(node.args[1], ast.Constant):
                        dropped_columns.add((node.args[0].value, node.args[1].value))

    for table_name, table in Base.metadata.tables.items():
        assert table_name in migrated_tables, f"Missing table in migrations: {table_name}"
        expected_cols = {c.name for c in table.columns}
        missing_cols = expected_cols - migrated_tables[table_name]
        assert not missing_cols, f"Table '{table_name}' missing columns across migrations: {missing_cols}"
        assert table_name in dropped_tables, f"downgrade() missing drop_table('{table_name}')"

    assert ("chat_sessions", "repository_id") in dropped_columns
    assert "document_chunks" in migrated_tables
    assert "document_chunks" in dropped_tables


def test_ci_and_k8s_manifests_are_consistent():
    repo_root = Path(__file__).resolve().parents[3]
    ci_text = (repo_root / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "requirements.txt" not in ci_text
    assert 'pip install -e ".[dev]"' in ci_text
    assert "npm run build" in ci_text

    worker_yaml = (repo_root / "k8s" / "worker-deployment.yaml").read_text(encoding="utf-8")
    assert "app.workers.worker" in worker_yaml
    assert "app.workers.tasks" not in worker_yaml

    configmap_yaml = (repo_root / "k8s" / "configmap.yaml").read_text(encoding="utf-8")
    assert 'APP_ENV: "production"' in configmap_yaml

    api_yaml = (repo_root / "k8s" / "api-deployment.yaml").read_text(encoding="utf-8")
    assert "/api/v1/health/live" in api_yaml
    assert "/api/v1/health/ready" in api_yaml

    svc_yaml = (repo_root / "k8s" / "service.yaml").read_text(encoding="utf-8")
    ingress_yaml = (repo_root / "k8s" / "ingress.yaml").read_text(encoding="utf-8")
    assert "repogenome-api-service" in svc_yaml
    assert "repogenome-api-service" in ingress_yaml
