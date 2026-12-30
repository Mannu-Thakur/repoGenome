import re
import structlog
from typing import Any, Optional
from app.ai.planner.models import IntentClassification, QueryType
from app.infrastructure.llm.base import Message

logger = structlog.get_logger(__name__)

_CAMEL_CASE_RE = re.compile(r"\b[A-Z][a-z]+(?:[A-Z][a-z0-9]*)+\b")
_FUNC_CALL_RE = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\(\)")
_BACKTICK_RE = re.compile(r"`([a-zA-Z_][a-zA-Z0-9_./:-]*)`")
_FILE_PATH_RE = re.compile(r"\b([a-zA-Z0-9_./-]+\.(?:py|ts|tsx|mts|cts|js|jsx|mjs|cjs|java|go|cpp|cxx|cc|c|hpp|hxx|hh|h|sql|yaml|yml|json))\b")
_API_ROUTE_RE = re.compile(r"(?:(?:GET|POST|PUT|DELETE|PATCH)\s+)?(/[a-zA-Z0-9_/{}/:-]+)")


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        clean = item.strip()
        if clean and clean not in seen:
            seen.add(clean)
            out.append(clean)
    return out


class IntentClassifier:
    def __init__(self, llm_provider: Optional[Any] = None) -> None:
        self.llm = llm_provider

    async def classify(self, query: str) -> IntentClassification:
        logger.info("Classifying query intent", query=query)
        if self.llm and hasattr(self.llm, "structured_generate"):
            try:
                system_prompt = (
                    "You are an intent classifier for a code architecture intelligence tool. "
                    "Categorize the user's question into one of: ARCHITECTURE, IMPACT, DEPENDENCY, GIT, RISK, CODE, UNKNOWN. "
                    "Extract any mentioned symbols (functions/classes), files, or APIs."
                )
                messages = [
                    Message(role="system", content=system_prompt),
                    Message(role="user", content=query),
                ]
                response = await self.llm.structured_generate(
                    messages=messages,
                    schema=IntentClassification,
                )
                if isinstance(response, IntentClassification):
                    logger.info("Classified intent", intent=response.query_type.value)
                    return response
            except Exception as e:
                logger.warning("LLM intent classification failed, falling back to rule classifier", error=str(e))

        q_lower = query.lower()
        q_type = QueryType.ARCHITECTURE
        if any(k in q_lower for k in ["impact", "blast radius", "affect", "change"]):
            q_type = QueryType.IMPACT
        elif any(k in q_lower for k in ["risk", "god class", "smell", "debt", "hotspot"]):
            q_type = QueryType.RISK
        elif any(k in q_lower for k in ["depend", "call", "table", "api"]):
            q_type = QueryType.DEPENDENCY
        elif any(k in q_lower for k in ["git", "commit", "author", "history"]):
            q_type = QueryType.GIT
        elif any(k in q_lower for k in ["code", "implement", "function", "class", "method"]):
            q_type = QueryType.CODE

        files = _FILE_PATH_RE.findall(query)
        apis = [m for m in _API_ROUTE_RE.findall(query) if m.startswith("/api") or m.count("/") >= 2]
        symbols = _CAMEL_CASE_RE.findall(query) + _FUNC_CALL_RE.findall(query)
        for token in _BACKTICK_RE.findall(query):
            if "/" in token and token.startswith("/"):
                apis.append(token)
            elif "." in token and any(token.endswith(ext) for ext in (".py", ".ts", ".tsx", ".js", ".jsx", ".java", ".go", ".cpp", ".sql")):
                files.append(token)
            else:
                symbols.append(token.replace("()", ""))

        return IntentClassification(
            query_type=q_type,
            symbols=_dedupe(symbols),
            files=_dedupe(files),
            apis=_dedupe(apis),
        )

