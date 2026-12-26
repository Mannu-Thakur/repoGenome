import json
import structlog
from typing import List, Dict, Any
from pydantic import BaseModel, ConfigDict, Field

logger = structlog.get_logger(__name__)


class ReasoningContext(BaseModel):
    model_config = ConfigDict(frozen=True)
    graph_data: List[Dict[str, Any]] = Field(default_factory=list)
    code_snippets: List[Dict[str, Any]] = Field(default_factory=list)
    git_history: List[Dict[str, Any]] = Field(default_factory=list)
    vector_chunks: List[Dict[str, Any]] = Field(default_factory=list)


def _estimate_tokens(item: Dict[str, Any]) -> int:
    # Conservative approximation: ~4 chars per token
    return max(1, len(json.dumps(item, default=str)) // 4)


def _trim_items(items: List[Dict[str, Any]], token_budget: int) -> List[Dict[str, Any]]:
    selected: List[Dict[str, Any]] = []
    used = 0
    for item in items:
        cost = _estimate_tokens(item)
        if used + cost > token_budget:
            continue
        selected.append(item)
        used += cost
    return selected


class ContextBuilder:
    def __init__(self, max_tokens: int = 16000) -> None:
        self.max_tokens = max(256, int(max_tokens))

    async def build(
        self,
        graph_results: List[Dict[str, Any]],
        code_results: List[Dict[str, Any]],
        git_results: List[Dict[str, Any]],
        vector_results: List[Dict[str, Any]],
    ) -> ReasoningContext:
        logger.info("Building reasoning context", max_tokens=self.max_tokens)

        # Allocate token budget across evidence sources prioritizing code & graph facts
        code_budget = int(self.max_tokens * 0.35)
        graph_budget = int(self.max_tokens * 0.25)
        vector_budget = int(self.max_tokens * 0.25)
        git_budget = self.max_tokens - (code_budget + graph_budget + vector_budget)

        return ReasoningContext(
            graph_data=_trim_items(graph_results, graph_budget),
            code_snippets=_trim_items(code_results, code_budget),
            git_history=_trim_items(git_results, git_budget),
            vector_chunks=_trim_items(vector_results, vector_budget),
        )
