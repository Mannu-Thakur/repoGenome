from typing import Any
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import Symbol
from app.domain.enums import SymbolType

class SymbolRepository(BaseRepository[Symbol]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Symbol)
    
    async def bulk_insert(self, symbols: list[dict[str, Any]]) -> int:
        if not symbols:
            return 0
            
        stmt = insert(Symbol).values(symbols)
        stmt = stmt.on_conflict_do_nothing(
            index_elements=['repository_version_id', 'qualified_name']
        )
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def search_by_name(self, version_id: UUID, query: str, limit: int) -> list[Symbol]:
        clean_q = (query or "").strip()
        if not clean_q:
            return []
        escaped_q = clean_q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        safe_limit = max(1, min(int(limit), 500))
        result = await self.session.execute(
            select(Symbol)
            .where(Symbol.repository_version_id == version_id)
            .where(Symbol.name.ilike(f'%{escaped_q}%', escape='\\'))
            .limit(safe_limit)
        )
        return list(result.scalars().all())
    
    async def get_by_qualified_name(self, version_id: UUID, qualified_name: str) -> Symbol | None:
        result = await self.session.execute(
            select(Symbol)
            .where(Symbol.repository_version_id == version_id)
            .where(Symbol.qualified_name == qualified_name)
        )
        return result.scalar_one_or_none()
    
    async def list_by_file(self, file_id: UUID) -> list[Symbol]:
        result = await self.session.execute(
            select(Symbol).where(Symbol.file_id == file_id)
        )
        return list(result.scalars().all())
    
    async def list_by_type(self, version_id: UUID, symbol_type: SymbolType) -> list[Symbol]:
        result = await self.session.execute(
            select(Symbol)
            .where(Symbol.repository_version_id == version_id)
            .where(Symbol.symbol_type == symbol_type)
        )
        return list(result.scalars().all())
    
    async def count_by_type(self, version_id: UUID) -> dict[str, int]:
        result = await self.session.execute(
            select(Symbol.symbol_type, func.count(Symbol.id))
            .where(Symbol.repository_version_id == version_id)
            .group_by(Symbol.symbol_type)
        )
        counts = {}
        for row in result.all():
            stype = row[0].value if hasattr(row[0], 'value') else str(row[0])
            # Fixed: row[1] gets the integer count; row.count would return a built-in method object
            counts[stype] = row[1]
        return counts
