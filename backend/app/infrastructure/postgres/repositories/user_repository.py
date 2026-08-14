from uuid import UUID
from datetime import datetime, timezone
from typing import Any
from sqlalchemy import select, update, exists
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import User

class UserRepository(BaseRepository[User]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, User)
    
    async def get_by_email(self, email: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.email == email)
        )
        return result.scalar_one_or_none()
    
    async def get_by_github_id(self, github_id: str) -> User | None:
        result = await self.session.execute(
            select(User).where(User.github_id == github_id)
        )
        return result.scalar_one_or_none()
    
    async def create(
        self,
        email: str,
        hashed_password: str | None,
        full_name: str,
        github_id: str | None = None,
        github_username: str | None = None
    ) -> User:
        return await super().create(
            email=email,
            hashed_password=hashed_password,
            full_name=full_name,
            github_id=github_id,
            github_username=github_username
        )
    
    async def update_last_login(self, user_id: UUID) -> None:
        await self.session.execute(
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
    
    async def email_exists(self, email: str) -> bool:
        result = await self.session.execute(
            select(exists().where(User.email == email))
        )
        return result.scalar_one()
