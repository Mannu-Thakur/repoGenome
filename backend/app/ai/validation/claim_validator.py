import re
import uuid
from typing import Any, List, Optional, Tuple
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import Symbol

logger = structlog.get_logger(__name__)

_CAMEL_CLAIM_RE = re.compile(r"\b([A-Z][a-z]+(?:[A-Z][a-z0-9]*)+)\b")
_CALL_CLAIM_RE = re.compile(r"\b([a-z_][a-zA-Z0-9_]{2,}\(\))")
_BACKTICK_CLAIM_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]{2,})(?:\(\))?`")

_STOP_TOKENS = {
    "The", "This", "That", "Based", "System", "Overview", "Summary", "Impact",
    "Risk", "High", "Medium", "Low", "Critical", "None", "True", "False",
    "FastAPI", "PostgreSQL", "Neo4j", "Redis", "Celery", "React", "TypeScript",
    "Python", "JavaScript", "Docker", "Kubernetes", "GitHub", "OpenAI", "Anthropic",
}


class ClaimValidator:
    def __init__(
        self,
        neo4j_driver: Optional[Any] = None,
        session: Optional[AsyncSession] = None,
        repository_version_id: Optional[uuid.UUID] = None,
    ) -> None:
        self.driver = neo4j_driver
        self.session = session
        self.repository_version_id = repository_version_id

    def extract_claims(self, answer: str) -> List[str]:
        candidates = (
            _CAMEL_CLAIM_RE.findall(answer)
            + _CALL_CLAIM_RE.findall(answer)
            + _BACKTICK_CLAIM_RE.findall(answer)
        )
        seen: set[str] = set()
        claims: List[str] = []
        for raw in candidates:
            clean = raw.strip()
            base = clean.replace("()", "")
            if not base or base in _STOP_TOKENS or base.lower() in {"true", "false", "null", "none"}:
                continue
            if clean not in seen:
                seen.add(clean)
                claims.append(clean)
        return claims

    async def _verify_with_neo4j(self, clean_names: List[str]) -> Optional[set[str]]:
        if not self.driver or not clean_names:
            return None
        try:
            params: dict[str, Any] = {"names": clean_names}
            version_clause = ""
            if self.repository_version_id is not None:
                version_clause = " AND n.repository_version_id = $version_id"
                params["version_id"] = str(self.repository_version_id)
            query = f"UNWIND $names AS name MATCH (n) WHERE n.name = name{version_clause} RETURN DISTINCT name"
            found: set[str] = set()
            if hasattr(self.driver, "execute_query"):
                res = await self.driver.execute_query(query, params)
                rows = res[0] if isinstance(res, tuple) and res else (res or [])
                for row in rows:
                    if isinstance(row, dict) and "name" in row:
                        found.add(str(row["name"]))
                    elif hasattr(row, "get") and row.get("name"):
                        found.add(str(row.get("name")))
                return found
            if hasattr(self.driver, "session"):
                async with self.driver.session() as session:
                    result = await session.run(query, params)
                    async for record in result:
                        found.add(str(record["name"]))
                return found
        except Exception as e:
            logger.warning("Neo4j batched claim validation failed", error=str(e))
        return None

    async def _verify_with_db(self, clean_names: List[str]) -> Optional[set[str]]:
        if not self.session or not clean_names:
            return None
        try:
            stmt = select(Symbol.name).where(Symbol.name.in_(clean_names))
            if self.repository_version_id is not None:
                stmt = stmt.where(Symbol.repository_version_id == self.repository_version_id)
            rows = (await self.session.execute(stmt)).scalars().all()
            return {str(name) for name in rows}
        except Exception as e:
            logger.warning("DB claim validation failed", error=str(e))
            return None

    async def validate(self, answer: str) -> Tuple[bool, List[str]]:
        logger.info("Validating claims in AI response")
        claims = self.extract_claims(answer)
        if not claims:
            return True, []

        clean_names = sorted({c.replace("()", "") for c in claims})
        verified = await self._verify_with_neo4j(clean_names)
        if verified is None:
            verified = await self._verify_with_db(clean_names)
        if verified is None:
            # Neither Neo4j nor DB verification backend is available
            return True, []

        unverified = [claim for claim in claims if claim.replace("()", "") not in verified]
        return len(unverified) == 0, unverified

