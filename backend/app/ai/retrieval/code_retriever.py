import uuid
import structlog
from typing import List, Dict, Any, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, select, or_
from app.domain.models import Symbol, FileRecord

logger = structlog.get_logger(__name__)


class CodeRetriever:
    def __init__(self, session: Optional[AsyncSession] = None) -> None:
        self.session = session

    async def retrieve_code(
        self,
        symbols: List[str],
        files: List[str],
        repository_version_id: Optional[uuid.UUID] = None,
        limit: int = 25,
    ) -> List[Dict[str, Any]]:
        logger.info(
            "Retrieving code snippets",
            symbols=symbols,
            files=files,
            repository_version_id=str(repository_version_id) if repository_version_id else None,
        )
        results: List[Dict[str, Any]] = []
        if not self.session or (not symbols and not files):
            return results

        try:
            filters = []
            if symbols:
                filters.append(Symbol.name.in_(symbols))
            if files:
                for f in files:
                    clean_f = f.strip()
                    if clean_f:
                        escaped_f = clean_f.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
                        filters.append(FileRecord.path.ilike(f"%{escaped_f}%", escape="\\"))
            if not filters:
                return results

            stmt = (
                select(Symbol, FileRecord)
                .join(
                    FileRecord,
                    and_(
                        Symbol.file_id == FileRecord.id,
                        Symbol.repository_version_id == FileRecord.repository_version_id,
                    ),
                    isouter=True,
                )
                .where(or_(*filters))
            )
            if repository_version_id is not None:
                stmt = stmt.where(Symbol.repository_version_id == repository_version_id)
            stmt = stmt.limit(max(1, min(int(limit), 100)))

            rows = list((await self.session.execute(stmt)).all())
            for s, f_rec in rows:
                file_path = f_rec.path if f_rec else s.qualified_name
                sym_type = s.symbol_type.value if hasattr(s.symbol_type, "value") else str(s.symbol_type)
                lang = s.language.value if hasattr(s.language, "value") else str(s.language)
                results.append(
                    {
                        "type": sym_type,
                        "name": s.name,
                        "qualified_name": s.qualified_name,
                        "language": lang,
                        "file_path": file_path,
                        "line_start": s.start_line,
                        "line_end": s.end_line,
                        "complexity": s.complexity,
                        "content": (
                            f"[{sym_type}] {s.qualified_name} "
                            f"({file_path}:{s.start_line}-{s.end_line}, complexity={s.complexity})"
                        ),
                    }
                )
        except Exception as e:
            logger.warning("Code retrieval error", error=str(e))

        return results
