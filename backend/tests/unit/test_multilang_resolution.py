from pathlib import Path

from app.domain.enums import SymbolType
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.call_analysis import CallAnalysisStage
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.import_analysis import ImportAnalysisStage
from app.workers.pipelines.stages.language_detect import LanguageDetectStage
from app.workers.pipelines.stages.normalize import NormalizeStage
from app.workers.pipelines.stages.parse import ParseStage
from app.workers.pipelines.stages.symbol_extraction import SymbolExtractionStage


async def _index(root: Path, sources: dict[str, str]) -> PipelineContext:
    for path, code in sources.items():
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(code, encoding="utf8")
    ctx = PipelineContext(job_id="multilang", workspace_path=str(root))
    for stage in (
        NormalizeStage(), LanguageDetectStage(), ParseStage(), SymbolExtractionStage(),
        ImportAnalysisStage(), CallAnalysisStage(), GraphBuildStage(),
    ):
        result = await stage.execute(ctx)
        assert result.success, result.error
    assert sorted(sources) == ctx.data["files"]
    return ctx


def _calls(ctx: PipelineContext) -> set[tuple[str, str]]:
    labels = {s["id"]: f"{s['file_path']}:{s['name']}" for s in ctx.data["symbols"]}
    return {(labels[c["caller_id"]], labels[c["callee_id"]]) for c in ctx.data["calls"]}


async def test_python_relative_imports_aliases_and_ambiguous_calls(tmp_path: Path) -> None:
    ctx = await _index(tmp_path, {
        "pkg/helper.py": "def save(): pass\ndef load(): pass",
        "other/helper.py": "def save(): pass",
        "pkg/ui/view.py": "from ..helper import save as put, load\ndef run(): put(); load()",
        "other/api.py": "import other.helper as db\ndef api(): db.save()",
        "unknown.py": "def broken(): save()",
    })
    assert _calls(ctx) == {
        ("pkg/ui/view.py:run", "pkg/helper.py:save"),
        ("pkg/ui/view.py:run", "pkg/helper.py:load"),
        ("other/api.py:api", "other/helper.py:save"),
    }
    assert ctx.data["edges_created"] == 6


async def test_tsx_arrow_js_modules_and_same_line_callers(tmp_path: Path) -> None:
    ctx = await _index(tmp_path, {
        "api/index.ts": "export const request = (n: number) => n;",
        "legacy/api.ts": "export function request() {}",
        "ui/Widget.tsx": "import { request as get } from '../api'; "
                         "const Widget = () => <p>{get(1)}</p>;",
        "ui/logic.mjs": "function fake() {} const run = () => fake();",
        "ui/helper.cjs": "const noop = function () {return 'fake()';};",
        "ui/service.mts": "export default function load() {}",
        "ui/client.cts": "import invoke from './service'; const start = () => invoke();",
    })
    assert _calls(ctx) == {
        ("ui/Widget.tsx:Widget", "api/index.ts:request"),
        ("ui/logic.mjs:run", "ui/logic.mjs:fake"),
        ("ui/client.cts:start", "ui/service.mts:load"),
    }
    assert ctx.data["edges_created"] == 5


async def test_cpp_declarators_structs_and_headers(tmp_path: Path) -> None:
    ctx = await _index(tmp_path, {
        "src/main.cc": '#include "calc.hpp"\nint main() {return Calc::sum(2);}',
        "src/calc.hpp": "struct Calc { static int sum(int a); };",
        "src/calc.cxx": "int Calc::sum(int a) {return a;}",
    })
    assert _calls(ctx) == {("src/main.cc:main", "src/calc.cxx:sum")}
    symbols = {s["qualified_name"]: s["symbol_type"] for s in ctx.data["symbols"]}
    assert symbols["Calc"] == SymbolType.CLASS
    assert symbols["Calc.sum"] == SymbolType.METHOD
    assert ctx.data["edges_created"] == 2
