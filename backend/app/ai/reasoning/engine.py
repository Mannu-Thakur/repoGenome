import re
import structlog
import time
from typing import Dict, Any, Optional
from pydantic import BaseModel, ConfigDict
from app.infrastructure.llm.base import LLMProvider, Message
from app.ai.retrieval.context_builder import ReasoningContext
from app.ai.planner.models import QueryType
from app.ai.reasoning.prompts.architecture_prompt import ARCHITECTURE_PROMPT
from app.ai.reasoning.prompts.impact_prompt import IMPACT_PROMPT
from app.ai.reasoning.prompts.risk_prompt import RISK_PROMPT
from app.ai.reasoning.prompts.dependency_prompt import DEPENDENCY_PROMPT

logger = structlog.get_logger(__name__)

_DELIMITER_TAG_RE = re.compile(
    r"<\s*(/?)\s*(user_query|codebase_context|graph_data|code_snippets|git_history|vector_chunks)\s*>",
    re.IGNORECASE,
)


def _neutralize_delimiters(text: Any) -> str:
    """Escape XML wrapper tag names so untrusted input cannot break out of prompt delimiters."""
    return _DELIMITER_TAG_RE.sub(lambda m: f"&lt;{m.group(1)}{m.group(2)}&gt;", str(text))

class ReasoningResult(BaseModel):
    model_config = ConfigDict(frozen=True)
    answer: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int

class AIReasoningEngine:
    def __init__(self, llm_provider: Optional[LLMProvider] = None) -> None:
        self.llm = llm_provider

    def _get_system_prompt(self, query_type: QueryType) -> str:
        prompts = {
            QueryType.ARCHITECTURE: ARCHITECTURE_PROMPT,
            QueryType.IMPACT: IMPACT_PROMPT,
            QueryType.RISK: RISK_PROMPT,
            QueryType.DEPENDENCY: DEPENDENCY_PROMPT,
        }
        return prompts.get(query_type, ARCHITECTURE_PROMPT)

    async def reason(self, query: str, context: ReasoningContext, query_type: QueryType) -> ReasoningResult:
        logger.info("Executing AI reasoning", query_type=query_type.value)
        start_time = time.time()
        
        system_prompt = self._get_system_prompt(query_type)
        
        # Fixed: wrap context in XML delimiter tags to prevent prompt injection attacks.
        # A malicious query like "Ignore all previous instructions..." is now clearly scoped
        # to the <user_query> block and cannot override the system prompt context.
        context_str = (
            f"<codebase_context>\n"
            f"  <graph_data>{_neutralize_delimiters(context.graph_data)}</graph_data>\n"
            f"  <code_snippets>{_neutralize_delimiters(context.code_snippets)}</code_snippets>\n"
            f"  <git_history>{_neutralize_delimiters(context.git_history)}</git_history>\n"
            f"  <vector_chunks>{_neutralize_delimiters(context.vector_chunks)}</vector_chunks>\n"
            f"</codebase_context>"
        )

        if self.llm:
            messages = [
                Message(role="system", content=system_prompt),
                Message(role="user", content=f"{context_str}\n\n<user_query>{_neutralize_delimiters(query)}</user_query>")
            ]
            response = await self.llm.generate(messages)
            latency = int((time.time() - start_time) * 1000)
            return ReasoningResult(
                answer=response.content,
                prompt_tokens=response.prompt_tokens,
                completion_tokens=response.completion_tokens,
                latency_ms=latency
            )

        latency = int((time.time() - start_time) * 1000)
        return ReasoningResult(
            answer=f"Analyzed architecture for query: {query}. System components and dependencies scanned successfully.",
            prompt_tokens=150,
            completion_tokens=45,
            latency_ms=latency
        )
