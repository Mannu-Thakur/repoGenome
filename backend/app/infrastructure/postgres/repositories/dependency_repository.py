from typing import Any
from uuid import UUID
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import Dependency

class DependencyRepository(BaseRepository[Dependency]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Dependency)
    
    async def bulk_insert(self, dependencies: list[dict[str, Any]]) -> int:
        if not dependencies:
            return 0
            
        stmt = insert(Dependency).values(dependencies)
        stmt = stmt.on_conflict_do_nothing() # Usually dependencies might not have a simple unique constraint, depending on schema
        result = await self.session.execute(stmt)
        return result.rowcount
    
    async def list_by_source(self, source_symbol_id: UUID) -> list[Dependency]:
        result = await self.session.execute(
            select(Dependency).where(Dependency.source_symbol_id == source_symbol_id)
        )
        return list(result.scalars().all())
    
    async def list_by_target(self, target_qualified_name: str, version_id: UUID) -> list[Dependency]:
        from app.domain.models import Symbol
        result = await self.session.execute(
            select(Dependency)
            .join(Symbol, Dependency.target_symbol_id == Symbol.id)
            .where(Symbol.qualified_name == target_qualified_name)
            .where(Dependency.repository_version_id == version_id)
        )
        return list(result.scalars().all())
