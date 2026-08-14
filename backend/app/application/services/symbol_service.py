import uuid
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from fastapi import HTTPException
from app.infrastructure.postgres.repositories.symbol_repository import SymbolRepository
from app.domain.models import RepositoryVersion, Symbol

logger = structlog.get_logger(__name__)

class SymbolService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def search_symbols(self, repository_id: uuid.UUID, query: str) -> List[Dict[str, Any]]:
        logger.info("Searching symbols", repository_id=str(repository_id), query=query)
        if not self.session:
            return []
            
        version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repository_id).order_by(RepositoryVersion.created_at.desc())
        v_result = await self.session.execute(version_stmt)
        version_id = v_result.scalars().first()
        if not version_id:
            return []

        repo = SymbolRepository(self.session)
        symbols = await repo.search_by_name(version_id, query, limit=50)
        return [
            {
                "id": str(s.id),
                "name": s.name,
                "qualified_name": s.qualified_name,
                "symbol_type": s.symbol_type.value if hasattr(s.symbol_type, 'value') else str(s.symbol_type),
                "file_record_id": str(s.file_id),
                "file_id": str(s.file_id)
            }
            for s in symbols
        ]

    async def get_symbol(self, repository_id: uuid.UUID, symbol_id: str) -> Dict[str, Any]:
        logger.info("Getting symbol", repository_id=str(repository_id), symbol_id=symbol_id)
        if not self.session:
            raise HTTPException(status_code=404, detail="Symbol not found")
            
        try:
            sym_uuid = uuid.UUID(symbol_id)
            repo = SymbolRepository(self.session)
            sym = await repo.get(sym_uuid)
            if sym:
                return {
                    "id": str(sym.id),
                    "name": sym.name,
                    "qualified_name": sym.qualified_name,
                    "symbol_type": sym.symbol_type.value if hasattr(sym.symbol_type, 'value') else str(sym.symbol_type),
                    "file_record_id": str(sym.file_id),
                    "file_id": str(sym.file_id)
                }
            raise HTTPException(status_code=404, detail=f"Symbol '{symbol_id}' not found")
        except ValueError:
            raise HTTPException(status_code=422, detail=f"Invalid symbol ID format: '{symbol_id}'")

