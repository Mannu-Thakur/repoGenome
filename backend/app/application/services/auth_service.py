import uuid
from typing import Optional
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from app.domain.models import User
from app.core.config import settings
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token
from app.schemas.auth import RegisterRequest, TokenResponse

logger = structlog.get_logger(__name__)

class AuthService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def register_user(self, user_in: RegisterRequest) -> User:
        normalized_email = str(user_in.email).strip().lower()
        logger.bind(email=normalized_email)
        hashed_password = hash_password(user_in.password)
        user = User(
            id=uuid.uuid4(),
            email=normalized_email,
            hashed_password=hashed_password,
            full_name=(user_in.full_name or "").strip() or None,
            is_active=True
        )
        self.session.add(user)
        await self.session.commit()
        await self.session.refresh(user)
        logger.info("User registered successfully")
        return user

    async def authenticate_user(self, email: str, password: str) -> Optional[User]:
        from sqlalchemy import select
        normalized_email = str(email).strip().lower()
        stmt = select(User).where(User.email == normalized_email)
        result = await self.session.execute(stmt)
        user = result.scalars().first()
        if not user or not user.is_active or not user.hashed_password:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    def create_token_for_user(self, user: User) -> TokenResponse:
        access_token = create_access_token(subject=str(user.id))
        refresh_token = create_refresh_token(subject=str(user.id))
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.security.access_token_expire_minutes * 60,
        )
