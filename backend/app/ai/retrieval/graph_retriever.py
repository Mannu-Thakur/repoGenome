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

        max_depth = max(1, min(int(params.max_depth), 5))
        logger.info("Retrieving graph paths", symbols=symbols, max_depth=max_depth)
        safe_query = f"""
        MATCH p=(n:Symbol)-[*1..{max_depth}]-(m)
        WHERE n.name IN $symbols
        RETURN [x IN nodes(p) | properties(x)] AS nodes,
               [r IN relationships(p) | type(r)] AS rels
        LIMIT 50
        """
        async with self.driver.session() as session:
            result = await session.run(safe_query, {"symbols": symbols})
            records = []
            async for record in result:
                records.append(dict(record))
            return records
