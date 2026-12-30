from types import SimpleNamespace
from uuid import uuid4

import networkx as nx

from app.analysis.architecture.algorithms import ArchitectureAlgorithms
from app.analysis.risk.calculator import RiskCalculator
from app.analysis.risk.policy import RiskPolicy
from app.analysis.risk.rules import RiskRuleEngine
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage


async def test_endpoint_and_distinct_relationships() -> None:
    src, dst = uuid4(), uuid4()
    handler = SimpleNamespace(file_path="api.py", handler_name="submit")
    context = PipelineContext(
        job_id="sample",
        data={
            "symbols": [
                {"id": src, "name": "submit", "file_path": "api.py"},
                {"id": dst, "name": "save", "file_path": "db.py"},
            ],
            "calls": [{"caller_id": src, "callee_id": dst}] * 2,
            "imports": [{"source_file": "api.py", "module": "db", "names": ["save"]}],
            "apis": [SimpleNamespace(handler=handler)],
        },
    )
    assert (await GraphBuildStage().execute(context)).success
    assert context.data["edges_created"] == 2
    assert (await RiskAnalysisStage().execute(context)).success
    assert context.data["risks"] == []


def test_coverage_requires_measurements() -> None:
    calculator = RiskCalculator(RiskPolicy(), RiskRuleEngine())
    assert not calculator.calculate_risk("a", "FILE", {}).findings
    measured = calculator.calculate_risk("a", "FILE", {"test_coverage": 0.0})
    assert measured.findings[0].finding_type == "low_test_coverage"


def test_isolated_nodes_form_independent_communities() -> None:
    graph = nx.DiGraph()
    graph.add_nodes_from(["a", "b"])
    assert ArchitectureAlgorithms(graph).detect_communities() == [{"a"}, {"b"}]


def test_parser_symbols_chunk_correctly_at_an_exclusive_line_boundary() -> None:
    from app.analysis.symbols.models import Location, ParsedFile, Symbol, SymbolType
    from app.infrastructure.embeddings.chunker import SemanticChunker

    location = Location((1, 0), (3, 0), 4, 23)
    symbol = Symbol("run", SymbolType.METHOD, location, "a.py", "v1", "", parent_name="Job")
    parsed = ParsedFile("a.py", "v1", "python", [symbol], [], [])
    source = "# a\ndef run():\n    pass\nother = 1"
    chunker = SemanticChunker()
    [chunk] = chunker.chunk_file(parsed, source)
    assert chunk["content"] == "def run():\n    pass"
    assert chunk["metadata"]["qualified_name"] == "Job.run"
    assert chunk["source_id"] == chunker.chunk_file(parsed, source)[0]["source_id"]


def test_fastapi_keyword_path_and_multi_method_routes() -> None:
    from app.analysis.api_analysis.extractors.fastapi_extractor import FastAPIExtractor

    source = """
routes = APIRouter(prefix="/orders")
@routes.api_route(path="/new", methods=["POST", "PUT"])
def submit(*, body: Order): pass
@routes.get(path="/all")
def all_orders(): pass
"""
    submit, listing = FastAPIExtractor().extract_from_source(source, "api.py")
    assert submit.path == "/orders/new" and submit.http_methods == ["POST", "PUT"]
    assert submit.request_model == "Order"
    assert listing.path == "/orders/all"


async def test_registration_without_display_name() -> None:
    from unittest.mock import AsyncMock, Mock, patch

    from app.application.services.auth_service import AuthService
    from app.schemas.auth import RegisterRequest

    session = Mock(commit=AsyncMock(), refresh=AsyncMock())
    data = RegisterRequest(email="example@example.org", password="example-password")
    with patch("app.application.services.auth_service.hash_password", return_value="hashed"):
        user = await AuthService(session).register_user(data)
    assert user.full_name is None
    session.commit.assert_awaited_once()


async def test_directed_cycles_deduplicate_rotations_only() -> None:
    from unittest.mock import AsyncMock, MagicMock

    from app.infrastructure.neo4j.queries.dependency_queries import DependencyQueries

    records = MagicMock()
    records.__aiter__.return_value = [
        {"cycle": list("abc")}, {"cycle": list("bca")}, {"cycle": list("acb")},
    ]
    driver = MagicMock()
    driver.session.return_value.__aenter__.return_value.run = AsyncMock(return_value=records)
    assert await DependencyQueries(driver).find_cycles("v") == [list("abc"), list("acb")]


def test_dependency_group_does_not_invent_a_path() -> None:
    from app.analysis.architecture.smell_detector import SmellDetector

    graph = nx.DiGraph()
    graph.add_edges_from([("a", "c"), ("c", "b"), ("b", "a")])
    graph.nodes["b"]["name"] = "Billing"
    smells = SmellDetector(graph, ArchitectureAlgorithms(graph)).detect_circular_dependencies()
    assert len(smells) == 3
    assert all("Billing" in item.description and " -> " not in item.description for item in smells)
