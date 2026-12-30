import asyncio
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.analysis.database_analysis.extractors.raw_sql import RawSQLExtractor
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.event_analysis import EventAnalysisStage
from app.workers.pipelines.stages.git_analysis import GitAnalysisStage
from app.workers.pipelines.stages.parse import ParseStage


def test_event_analysis_filters_comments_empty_and_celery_kwargs():
    ctx = PipelineContext(
        job_id="ev-job",
        data={
            "file_sources": {
                "worker.py": "\n".join([
                    '# publisher.publish("ignored.comment")',
                    '// emitter.emit("ignored.js")',
                    '@celery_app.task(bind=True)',
                    '@celery_app.task(name="tasks.reindex")',
                    'publisher.publish("order.created")',
                    'emitter.emit("")',
                    'some_task.delay(payload)',
                ])
            }
        },
    )
    res = asyncio.run(EventAnalysisStage().execute(ctx))
    assert res.success
    channels = [e["channel"] for e in ctx.data["events"]]
    assert "tasks.reindex" in channels
    assert "order.created" in channels
    assert "ignored.comment" not in channels
    assert "ignored.js" not in channels
    assert "bind" not in channels
    assert "payload" not in channels
    assert "" not in channels


def test_raw_sql_extractor_avoids_comments_and_english_prose():
    src = "\n".join([
        "# SELECT id FROM users",
        "// DELETE FROM sessions",
        "-- UPDATE accounts SET active = false",
        "Update status from UI when button clicked",
        "Delete item from cache",
        'sql = "SELECT id, email FROM users WHERE active = 1"',
        'ins = "INSERT INTO audit_events (action) VALUES (:a)"',
        'upd = "UPDATE repositories SET deleted_at = NOW()"',
        'dlt = "DELETE FROM chat_sessions WHERE id = :id"',
    ])
    queries = asyncio.run(RawSQLExtractor().extract_raw_sql(src, "service.py"))
    pairs = [(q.operation_type, q.tables_involved[0]) for q in queries]
    assert pairs == [
        ("SELECT", "users"),
        ("INSERT", "audit_events"),
        ("UPDATE", "repositories"),
        ("DELETE", "chat_sessions"),
    ]


def test_parse_and_git_stages_offload_sync_work_to_threads(tmp_path: Path):
    (tmp_path / ".git").mkdir()
    (tmp_path / "mod.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")

    ctx = PipelineContext(
        job_id="thr-job",
        workspace_path=str(tmp_path),
        data={"files": ["mod.py"]},
    )

    fake_analyzer = MagicMock()
    fake_analyzer.__enter__.return_value = fake_analyzer
    fake_analyzer.get_commits.return_value = []
    fake_analyzer.summarize_churn.return_value = {}

    async def _run():
        p_res = await ParseStage().execute(ctx)
        assert p_res.success
        assert "mod.py" in ctx.data["ast"]

        with patch("app.workers.pipelines.stages.git_analysis.GitAnalyzer", return_value=fake_analyzer):
            g_res = await GitAnalysisStage().execute(ctx)
            assert g_res.success
            fake_analyzer.get_commits.assert_called_once()
            fake_analyzer.summarize_churn.assert_called_once()

    asyncio.run(_run())


def test_nginx_and_compose_hardening_configs():
    repo_root = Path(__file__).resolve().parents[3]
    nginx_conf = (repo_root / "frontend" / "nginx.conf").read_text(encoding="utf-8")
    assert "server_tokens off;" in nginx_conf
    assert "client_max_body_size 500m;" in nginx_conf
    assert "Content-Security-Policy" in nginx_conf
    assert "Permissions-Policy" in nginx_conf
    assert "X-Permitted-Cross-Domain-Policies" in nginx_conf

    compose = (repo_root / "backend" / "docker-compose.yml").read_text(encoding="utf-8")
    assert compose.count("celery -A app.workers.worker inspect ping") == 3
    assert compose.count("no-new-privileges:true") == 4
