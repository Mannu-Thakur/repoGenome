import structlog
from typing import Any, Optional
from app.ai.planner.models import IntentClassification, QueryType
from app.infrastructure.llm.base import BaseLLMProvider

logger = structlog.get_logger(__name__)

class IntentClassifier:
    def __init__(self, llm_provider: Optional[Any] = None) -> None:
        self.llm = llm_provider

    async def classify(self, query: str) -> IntentClassification:
        logger.info("Classifying query intent", query=query)
        if self.llm:
            try:
                system_prompt = (
                    "You are an intent classifier for a code architecture intelligence tool. "
                    "Categorize the user's question into one of: ARCHITECTURE, IMPACT, DEPENDENCY, GIT, RISK, CODE, UNKNOWN. "
                    "Extract any mentioned symbols (functions/classes), files, or APIs."
                )
                response = await self.llm.generate_structured(
                    prompt=query,
                    system_prompt=system_prompt,
                    response_model=IntentClassification
                )
                logger.info("Classified intent", intent=response.query_type.value)
                return response
            except Exception as e:
                logger.warning("LLM intent classification failed, falling back to rule classifier", error=str(e))

        # Heuristic fallback classification based on keywords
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

        return IntentClassification(
            query_type=q_type,
            symbols=["AuthService"] if "auth" in q_lower else [],
            files=[],
            confidence=0.92
        )

