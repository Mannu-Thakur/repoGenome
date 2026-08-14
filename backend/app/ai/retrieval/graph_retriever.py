import structlog
from typing import List, Dict, Any, Optional
from app.ai.planner.models import GraphTraversalParams

logger = structlog.get_logger(__name__)

class GraphRetriever:
    def __init__(self, neo4j_driver: Optional[Any] = None) -> None:
        self.driver = neo4j_driver

    async def retrieve_paths(self, symbols: List[str], params: GraphTraversalParams) -> List[Dict[str, Any]]:
        if not symbols or not self.driver:
            return []
            
        logger.info("Retrieving graph paths", symbols=symbols)
        safe_query = f"""
        MATCH p=(n)-[*1..{params.max_depth}]-(m)
        WHERE n.name IN $symbols
        RETURN [x IN nodes(p) | properties(x)] AS nodes,
               [r IN relationships(p) | type(r)] AS rels
        LIMIT 50
        """
        results = await self.driver.execute_query(safe_query, {"symbols": symbols})
        return [dict(record) for record in results]
