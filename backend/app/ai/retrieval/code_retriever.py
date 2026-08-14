import structlog
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.domain.models import Symbol, FileRecord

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
            # Fixed: join FileRecord to get the actual file path instead of storing qualified_name as file_path
            stmt = (
                select(Symbol, FileRecord)
                .join(FileRecord, Symbol.file_id == FileRecord.id, isouter=True)
                .where(Symbol.name.in_(symbols))
            )
            rows = list((await self.session.execute(stmt)).all())
            for s, f_rec in rows:
                results.append({
                    "type": "symbol",
                    "name": s.name,
                    "file_path": f_rec.path if f_rec else s.qualified_name,  # Fixed: use actual file path
                    "line_start": s.start_line,
                    "line_end": s.end_line,
                    "content": f"# {s.name} [{s.start_line}-{s.end_line}] in {f_rec.path if f_rec else s.qualified_name}"
                })
        except Exception as e:
            logger.warning("Code retrieval error", error=str(e))

        return results
