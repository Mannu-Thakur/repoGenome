"""Small source fixtures with independently declared dependency outcomes."""
import pytest

from app.analysis.symbols.extractor import SymbolExtractor
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.symbol_extraction import SymbolExtractionStage
from app.workers.pipelines.stages.import_analysis import ImportAnalysisStage
from app.workers.pipelines.stages.call_analysis import CallAnalysisStage
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.module_resolver import ModuleIndex


@pytest.mark.parametrize("source,module,paths,expected", [
    ("a.py","tools",["tools.py"],"tools.py"),
    ("pkg/a.py",".tools",["pkg/tools.py"],"pkg/tools.py"),
    ("pkg/a.py",".tools",["other/tools.py"],None),
    ("pkg/sub/a.py","..tools",["pkg/tools.py"],"pkg/tools.py"),
    ("pkg/sub/a.py","...tools",["tools.py"],"tools.py"),
    ("pkg/a.py",".",["pkg/__init__.py"],"pkg/__init__.py"),
    ("pkg/a.py","tools",["one/tools.py","two/tools.py"],None),
    ("a.py","tools",["tools.js"],None),
    ("a.py","",["tools.py"],None),
    ("pkg/a.ts","./tools",["pkg/tools.ts"],"pkg/tools.ts"),
    ("pkg/a.ts","./tools.js",["pkg/tools.ts"],"pkg/tools.ts"),
    ("pkg/a.mts","./tools.js",["pkg/tools.mts"],"pkg/tools.mts"),
    ("pkg/a.tsx","./tools",["pkg/tools.tsx"],"pkg/tools.tsx"),
    ("pkg/a.ts","./tools",["pkg/tools/index.ts"],"pkg/tools/index.ts"),
    ("pkg/a.ts","../shared",["shared.ts"],"shared.ts"),
    ("pkg/a.ts","./tools",["pkg/tools.ts","pkg/tools.js"],None),
    ("pkg/a.ts","external",["other/external.ts"],None),
    ("pkg/a.ts","./missing",["pkg/tools.ts"],None),
    ("a.js","./lib.cjs",["lib.cjs"],"lib.cjs"),
    ("src/a.cpp","local.hpp",["src/local.hpp"],"src/local.hpp"),
    ("src/a.cc","../shared.h",["shared.h"],"shared.h"),
    ("src/a.c","shared.h",["shared.h"],"shared.h"),
    ("src/a.c","missing.h",["shared.h"],None),
    ("src/a.cpp","common.h",["x/common.h","y/common.h"],None),
    ("src/Main.java","example.Service",["src/example/Service.java"],"src/example/Service.java"),
    ("src/Main.java","example.Service",["one/example/Service.java","two/example/Service.java"],None),
    ("pkg/a.py",".tools",["pkg/other.py","pkg/tools/__init__.py"],"pkg/tools/__init__.py"),
    ("src/a.ts","./utils",["src/UTILS.ts"],None),
    ("src/a.py",".utils",["src/utils.py","lib/utils.py"],"src/utils.py"),
    ("src/a.ts","./missing",[] ,None),
])
def test_module_fixture(source: str,module: str,paths: list[str],expected: str | None) -> None:
    assert ModuleIndex(paths).resolve(source,module) == expected
    assert ModuleIndex(reversed(paths)).resolve(source,module) == expected


@pytest.mark.parametrize("files,expected", [
    ({"one/a.py":"def run(logger): return logger.info()","other/helper.py":"def info(): pass"}, set()),
    ({"one/a.ts":"import {load} from 'external'; export function run(){load()}","other/external.ts":"export function load(){}"},set()),
    ({"one/a.py":"from . import tools\ndef run(): return tools.helper()","one/tools.py":"def helper(): pass"},{("run","helper")}),
    ({"one/a.py":"from .tools import b; from .tools import c as d\ndef run(): b(); d()","one/tools.py":"def b(): pass\ndef c(): pass"},{("run","b"),("run","c")}),
])
async def test_call_edges(files: dict[str,str],expected: set[tuple[str,str]]) -> None:
    ctx = PipelineContext("golden", data={"file_sources":files, "languages":{p:"python" if p.endswith(".py") else "typescript" for p in files}, "ast":{p:SymbolExtractor.extract(s,p,"golden") for p,s in files.items()}})
    for stage in (SymbolExtractionStage(), ImportAnalysisStage(), CallAnalysisStage(), GraphBuildStage()):
        assert (await stage.execute(ctx)).success
    by_id = {s["id"]: s["name"] for s in ctx.data["symbols"]}
    actual = {(by_id[e["caller_id"]],by_id[e["callee_id"]]) for e in ctx.data["calls"]}
    assert actual == expected
