from uuid import UUID
from datetime import datetime, timezone
from sqlalchemy import select, update
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import Repository, RepositorySource

class RepositoryRepository(BaseRepository[Repository]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Repository)
    
    async def list_by_project(self, project_id: UUID, cursor: UUID | None, limit: int) -> tuple[list[Repository], bool]:
        query = select(Repository).where(
            Repository.project_id == project_id,
            Repository.deleted_at.is_(None)
        ).order_by(Repository.id.desc())
        
        if cursor:
            # Assuming descending order cursor based on UUID
            query = query.where(Repository.id < cursor)
            
        query = query.limit(limit + 1)
        result = await self.session.execute(query)
        items = list(result.scalars().all())
        
        has_more = len(items) > limit
        if has_more:
            items.pop()
            
        return items, has_more
    
    async def get_with_source(self, repo_id: UUID) -> tuple[Repository, RepositorySource | None] | None:
        result = await self.session.execute(
            select(Repository)
            .options(joinedload(Repository.sources))
            .where(Repository.id == repo_id)
            .where(Repository.deleted_at.is_(None))
        )
        repo = result.unique().scalar_one_or_none()
        if not repo:
            return None
        source = repo.sources[0] if repo.sources else None
        return repo, source
    
    async def get_by_source_url(self, source_url: str) -> Repository | None:
        result = await self.session.execute(
            select(Repository)
            .join(Repository.sources)
            .where(RepositorySource.source_url == source_url)
            .where(Repository.deleted_at.is_(None))
        )
        return result.scalars().first()
    
    async def soft_delete(self, repo_id: UUID) -> None:
        await self.session.execute(
            update(Repository)
            .where(Repository.id == repo_id)
            .values(deleted_at=datetime.now(timezone.utc))
        )
    
    async def get_active(self, repo_id: UUID) -> Repository | None:
        result = await self.session.execute(
            select(Repository)
            .where(Repository.id == repo_id)
            .where(Repository.deleted_at.is_(None))
        )
        return result.scalar_one_or_none()
