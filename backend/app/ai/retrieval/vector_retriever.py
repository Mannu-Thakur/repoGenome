import structlog
from typing import List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

logger = structlog.get_logger(__name__)

class VectorRetriever:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def retrieve_similar_chunks(self, embedding: List[float], top_k: int = 5) -> List[Dict[str, Any]]:
        logger.info("Retrieving similar chunks from pgvector", top_k=top_k)
        
        # Using pgvector cosine distance operator <=>
        stmt = text("""
            SELECT id, file_path, content, 1 - (embedding <=> :embedding) AS similarity
            FROM document_chunks
            ORDER BY embedding <=> :embedding
            LIMIT :top_k
        """)
        
        results = []
        db_result = await self.session.execute(stmt, {"embedding": str(embedding), "top_k": top_k})
        for row in db_result.fetchall():
            results.append({
                "id": str(row[0]),
                "file_path": row[1],
                "content": row[2],
                "similarity": row[3]
            })
            
        return results
