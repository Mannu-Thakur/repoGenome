import math
from typing import Any, Dict, List, Optional
import uuid
import structlog
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

logger = structlog.get_logger(__name__)


class VectorRetriever:
    def __init__(self, session: Optional[AsyncSession]) -> None:
        self.session = session

    async def retrieve_similar_chunks(
        self,
        embedding: List[float],
        top_k: int = 5,
        repository_version_id: Optional[uuid.UUID] = None,
    ) -> List[Dict[str, Any]]:
        if not self.session or not embedding:
            return []

        dialect_name = ""
        try:
            bind = self.session.get_bind()
            dialect_name = bind.dialect.name if bind is not None else ""
        except Exception:
            dialect_name = ""

        # pgvector <=> cosine distance operator is PostgreSQL-specific
        if dialect_name != "postgresql":
            logger.debug("Skipping pgvector search on non-PostgreSQL dialect", dialect=dialect_name)
            return []

        logger.info("Retrieving similar chunks from pgvector", top_k=top_k)
        try:
            clean_floats = [float(x) for x in embedding]
        except (TypeError, ValueError):
            logger.warning("Skipping vector search with non-numeric embedding")
            return []
        if not all(math.isfinite(x) for x in clean_floats):
            logger.warning("Skipping vector search with non-finite embedding value")
            return []
        vec_literal = "[" + ",".join(str(x) for x in clean_floats) + "]"
        safe_top_k = max(1, min(int(top_k), 50))

        if repository_version_id is not None:
            stmt = text(
                """
                SELECT id, file_path, content, 1 - (embedding <=> CAST(:embedding AS vector)) AS similarity
                FROM document_chunks
                WHERE repository_version_id = :version_id AND embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:embedding AS vector)
                LIMIT :top_k
                """
            )
            params: Dict[str, Any] = {
                "embedding": vec_literal,
                "version_id": repository_version_id,
                "top_k": safe_top_k,
            }
        else:
            stmt = text(
                """
                SELECT id, file_path, content, 1 - (embedding <=> CAST(:embedding AS vector)) AS similarity
                FROM document_chunks
                WHERE embedding IS NOT NULL
                ORDER BY embedding <=> CAST(:embedding AS vector)
                LIMIT :top_k
                """
            )
            params = {"embedding": vec_literal, "top_k": safe_top_k}

        try:
            db_result = await self.session.execute(stmt, params)
            return [
                {
                    "id": str(row[0]),
                    "file_path": row[1],
                    "content": row[2],
                    "similarity": float(row[3]) if row[3] is not None else 0.0,
                }
                for row in db_result.fetchall()
            ]
        except Exception as err:
            logger.warning("Vector retrieval query failed", error=str(err))
            return []
