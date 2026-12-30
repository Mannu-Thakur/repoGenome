from typing import Generic, TypeVar, Type, Any
from uuid import UUID
from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.base import UUIDMixin

T = TypeVar('T', bound=UUIDMixin)

class BaseRepository(Generic[T]):
    def __init__(self, session: AsyncSession, model: Type[T]):
        self.session = session
        self.model = model
    
    async def get_by_id(self, id: UUID) -> T | None:
        result = await self.session.execute(select(self.model).where(self.model.id == id))
        return result.scalar_one_or_none()

    async def get(self, id: UUID) -> T | None:
        return await self.get_by_id(id)
    
    async def get_by_id_or_raise(self, id: UUID) -> T:
        obj = await self.get_by_id(id)
        if obj is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError(f'{self.model.__name__} {id} not found')
        return obj
    
    async def create(self, **kwargs: Any) -> T:
        obj = self.model(**kwargs)
        self.session.add(obj)
        await self.session.flush()
        await self.session.refresh(obj)
        return obj
    
    async def update(self, id: UUID, **kwargs: Any) -> T | None:
        if not kwargs:
            return await self.get_by_id(id)
        await self.session.execute(
            update(self.model).where(self.model.id == id).values(**kwargs)
        )
        return await self.get_by_id(id)

    async def delete(self, id: UUID) -> bool:
        result = await self.session.execute(delete(self.model).where(self.model.id == id))
        return (result.rowcount or 0) > 0
    
    async def count(self, **filters: Any) -> int:
        query = select(func.count()).select_from(self.model)
        for key, value in filters.items():
            query = query.where(getattr(self.model, key) == value)
        result = await self.session.execute(query)
        return result.scalar_one()
