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

class ContextBuilder:
    def __init__(self, max_tokens: int = 16000) -> None:
        self.max_tokens = max_tokens

    async def build(
        self,
        graph_results: List[Dict[str, Any]],
        code_results: List[Dict[str, Any]],
        git_results: List[Dict[str, Any]],
        vector_results: List[Dict[str, Any]]
    ) -> ReasoningContext:
        logger.info("Building reasoning context")
        
        # In a real implementation, we would tokenize and trim to max_tokens.
        # For now, we simply assemble.
        return ReasoningContext(
            graph_data=graph_results,
            code_snippets=code_results,
            git_history=git_results,
            vector_chunks=vector_results
        )
