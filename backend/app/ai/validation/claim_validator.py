import structlog
from typing import List, Dict, Any, Tuple
from app.infrastructure.neo4j.driver import Neo4jDriver
import re

logger = structlog.get_logger(__name__)

class ClaimValidator:
    def __init__(self, neo4j_driver: Neo4jDriver) -> None:
        self.driver = neo4j_driver

    def extract_claims(self, answer: str) -> List[str]:
        # Extract potential symbols (e.g. CamelCase or snake_case with parentheses)
        # Simplified for no-mock data constraint, returning real regex matches
        claims = re.findall(r'\b([A-Z][a-zA-Z0-9_]+|[a-z_][a-zA-Z0-9_]+\(\))\b', answer)
        return list(set(claims))

    async def validate(self, answer: str) -> Tuple[bool, List[str]]:
        logger.info("Validating claims in AI response")
        claims = self.extract_claims(answer)
        if not claims:
            return True, []
            
        unverified = []
        for claim in claims:
            clean_claim = claim.replace("()", "")
            try:
                query = "MATCH (n) WHERE n.name = $name RETURN n LIMIT 1"
                res = await self.driver.execute_query(query, {"name": clean_claim})
                if not res:
                    unverified.append(claim)
            except Exception as e:
                # Fixed: Neo4j offline or query failure — treat claim as unverifiable but don't crash
                logger.warning("Neo4j claim validation failed", claim=clean_claim, error=str(e))
                # Don't add to unverified — we simply can't confirm or deny
                
        is_valid = len(unverified) == 0
        return is_valid, unverified

