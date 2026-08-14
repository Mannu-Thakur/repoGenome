import structlog
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.models import Symbol

logger = structlog.get_logger(__name__)

class CodeRetriever:
    def __init__(self, session: Optional[AsyncSession] = None) -> None:
        self.session = session

    async def retrieve_code(self, symbols: List[str], files: List[str]) -> List[Dict[str, Any]]:
        logger.info("Retrieving code snippets", symbols=symbols, files=files)
        results = []
        if not self.session or not symbols:
            return results
            
        try:
            stmt = select(Symbol).where(Symbol.name.in_(symbols))
            syms = list((await self.session.execute(stmt)).scalars().all())
            for s in syms:
                results.append({
                    "type": "symbol",
                    "name": s.name,
                    "file_path": s.qualified_name,
                    "line_start": s.start_line,
                    "line_end": s.end_line,
                    "content": f"# Symbol {s.name} ({s.qualified_name})"
                })
        except Exception as e:
            logger.warning("Code retrieval error", error=str(e))

        return results

