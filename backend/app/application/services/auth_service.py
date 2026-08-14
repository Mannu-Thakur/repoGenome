import uuid
from typing import Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import User
from app.core.exceptions import NotFoundException
from app.core.security import get_password_hash, verify_password, create_access_token
from app.schemas.auth import UserCreate, Token

logger = structlog.get_logger(__name__)

class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def register_user(self, user_in: UserCreate) -> User:
        logger.bind(email=user_in.email)
        hashed_password = get_password_hash(user_in.password)
        user = User(
            id=uuid.uuid4(),
            email=user_in.email,
            hashed_password=hashed_password,
            is_active=True
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        logger.info("User registered successfully")
        return user

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        from sqlalchemy import select
        stmt = select(User).where(User.email == email)
        result = await self.session.execute(stmt)
        user = result.scalars().first()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    def create_token_for_user(self, user: User) -> Token:
        access_token = create_access_token(data={"sub": str(user.id)})
        return Token(access_token=access_token, token_type="bearer")
