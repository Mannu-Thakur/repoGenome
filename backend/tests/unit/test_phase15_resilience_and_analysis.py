import asyncio
from unittest.mock import patch

import networkx as nx

from app.ai.retrieval.context_builder import ContextBuilder
from app.analysis.architecture.algorithms import ArchitectureAlgorithms
from app.analysis.architecture.layer_validator import LayerValidator
from app.analysis.architecture.smell_detector import SmellDetector
from app.infrastructure.postgres import session as pg_session
from app.infrastructure.redis.pubsub import RepositoryEventPublisher


def test_dispose_engine_resets_session_factory():
    orig_engine = pg_session._engine
    orig_factory = pg_session._session_factory

    class _FakeEngine:
        disposed = False

        async def dispose(self):
            self.disposed = True

    fake_eng = _FakeEngine()
    try:
        pg_session._engine = fake_eng  # type: ignore[assignment]
        pg_session._session_factory = object()  # type: ignore[assignment]
        asyncio.run(pg_session.dispose_engine())
        assert fake_eng.disposed is True
        assert pg_session._engine is None
        assert pg_session._session_factory is None
    finally:
        pg_session._engine = orig_engine
        pg_session._session_factory = orig_factory


def test_pubsub_safely_noops_when_redis_unavailable():
    pub = RepositoryEventPublisher()

    async def _run():
        with patch("app.infrastructure.redis.pubsub.get_redis_client", return_value=None):
            await pub.publish_progress("repo-1", "job-1", "job_progress", {"progress": 50})
            events = [ev async for ev in pub.subscribe_channel("repo:repo-1")]
            assert events == []

    asyncio.run(_run())


def test_layer_validator_uses_segment_boundaries_and_deduplicates():
    validator = LayerValidator(
        {
            "api": ["service"],
            "service": ["domain"],
            "domain": [],
            "core": [],
        }
    )
    # "rapid" must NOT match "api"; "score" must NOT match "core"
    assert validator.identify_layer("app/utils/rapid_formatter.py:format") == "Unknown"
    assert validator.identify_layer("app/utils/score_calc.py:compute") == "Unknown"
    assert validator.identify_layer("app/api/orders.py:create") == "api"
    assert validator.identify_layer("app/domain/order.py:Order") == "domain"

    violations = validator.validate_dependencies(
        [
            ("app/domain/order.py:Order", "app/api/orders.py:create"),
            ("app/domain/order.py:Order", "app/api/orders.py:create"),
        ]
    )
    assert len(violations) == 1
    assert violations[0].source_layer == "domain"
    assert violations[0].target_layer == "api"


def test_smell_detector_truncates_large_scc_descriptions_and_caches_degrees():
    graph = nx.DiGraph()
    nodes = [f"svc_{i:02d}" for i in range(16)]
    for i in range(len(nodes)):
        graph.add_edge(nodes[i], nodes[(i + 1) % len(nodes)])

    algos = ArchitectureAlgorithms(graph)
    with (
        patch.object(algos, "compute_fan_in", wraps=algos.compute_fan_in) as spy_in,
        patch.object(algos, "compute_fan_out", wraps=algos.compute_fan_out) as spy_out,
    ):
        smells = SmellDetector(graph, algos).run_all()

    assert spy_in.call_count == 1
    assert spy_out.call_count == 1
    cyc = [s for s in smells if s.smell_type == "Circular Dependency"]
    assert len(cyc) == 16
    assert "(+4 more)" in cyc[0].description


def test_context_builder_skips_oversized_item_and_keeps_smaller_items():
    builder = ContextBuilder(max_tokens=400)
    # code_budget is 35% of 400 = 140 tokens (~560 chars)
    big_snippet = {"path": "huge.py", "content": "x" * 2000}
    small_snippet = {"path": "small.py", "content": "def ok(): return 1"}

    ctx = asyncio.run(
        builder.build(
            graph_results=[],
            code_results=[big_snippet, small_snippet],
            git_results=[],
            vector_results=[],
        )
    )
    assert [s["path"] for s in ctx.code_snippets] == ["small.py"]
