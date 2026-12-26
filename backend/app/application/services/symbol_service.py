import uuid
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException
from app.domain.models import FileRecord, Repository, RepositoryVersion, Symbol

logger = structlog.get_logger(__name__)


def _serialize_symbol(s: Symbol, file_path: str = "") -> Dict[str, Any]:
    return {
        "id": str(s.id),
        "name": s.name,
        "qualified_name": s.qualified_name,
        "symbol_type": s.symbol_type.value if hasattr(s.symbol_type, "value") else str(s.symbol_type),
        "file_record_id": str(s.file_id),
        "file_id": str(s.file_id),
        "file_path": file_path,
        "start_line": s.start_line,
        "end_line": s.end_line,
        "complexity": s.complexity,
        "signature": s.signature,
    }


class SymbolService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def search_symbols(self, repository_id: uuid.UUID, query: str) -> List[Dict[str, Any]]:
        logger.info("Searching symbols", repository_id=str(repository_id), query=query)
        if not self.session:
            return []

        version_stmt = (
            select(RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .where(RepositoryVersion.repository_id == repository_id, Repository.deleted_at.is_(None))
            .order_by(RepositoryVersion.created_at.desc())
        )
        version_id = (await self.session.execute(version_stmt)).scalars().first()
        if not version_id:
            return []

        sym_stmt = (
            select(Symbol, FileRecord.path)
            .outerjoin(FileRecord, Symbol.file_id == FileRecord.id)
            .where(Symbol.repository_version_id == version_id)
        )
        clean_q = (query or "").strip()
        if clean_q:
            escaped_q = clean_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sym_stmt = sym_stmt.where(Symbol.name.ilike(f"%{escaped_q}%", escape="\\"))
        rows = (await self.session.execute(sym_stmt.limit(50))).all()
        return [_serialize_symbol(sym, fp or "") for sym, fp in rows]

    async def get_symbol(self, repository_id: uuid.UUID, symbol_id: str) -> Dict[str, Any]:
        logger.info("Getting symbol", repository_id=str(repository_id), symbol_id=symbol_id)
        if not self.session:
            raise HTTPException(status_code=404, detail="Symbol not found")

        try:
            sym_uuid = uuid.UUID(symbol_id)
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid symbol ID format: '{symbol_id}'")

        # Enforce repository ownership and soft-delete check to prevent cross-repo IDOR
        stmt = (
            select(Symbol, FileRecord.path)
            .join(RepositoryVersion, Symbol.repository_version_id == RepositoryVersion.id)
            .join(Repository, RepositoryVersion.repository_id == Repository.id)
            .outerjoin(FileRecord, Symbol.file_id == FileRecord.id)
            .where(
                Symbol.id == sym_uuid,
                Repository.id == repository_id,
                Repository.deleted_at.is_(None),
            )
        )
        row = (await self.session.execute(stmt)).first()
        if row:
            sym, file_path = row
            return _serialize_symbol(sym, file_path or "")
        raise HTTPException(status_code=404, detail=f"Symbol '{symbol_id}' not found")

