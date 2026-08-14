import structlog
from app.ai.planner.models import (
    QueryPlan, IntentClassification, RetrievalStrategy,
    GraphTraversalParams, QueryType
)

logger = structlog.get_logger(__name__)

class QueryPlanner:
    async def create_plan(self, intent: IntentClassification) -> QueryPlan:
        logger.info("Creating query plan for intent", query_type=intent.query_type.value)
        
        strategy = RetrievalStrategy.HYBRID
        graph_params = GraphTraversalParams(
            max_depth=2,
            node_types=["Symbol", "File", "API"],
            relationship_types=["CALLS", "DEFINES", "IMPLEMENTS", "DEPENDS_ON"]
        )
        require_git = False
        
        if intent.query_type == QueryType.GIT:
            require_git = True
            strategy = RetrievalStrategy.HYBRID
        elif intent.query_type == QueryType.IMPACT:
            graph_params = GraphTraversalParams(
                max_depth=4,
                node_types=["Symbol", "File", "API"],
                relationship_types=["CALLS", "DEFINES", "IMPLEMENTS", "DEPENDS_ON", "MODIFIED_TOGETHER"]
            )
        
        plan = QueryPlan(
            intent=intent,
            strategy=strategy,
            graph_params=graph_params,
            top_k_vectors=10,
            require_git_history=require_git
        )
        
        logger.debug("Query plan created", plan_id=str(plan.plan_id))
        return plan
