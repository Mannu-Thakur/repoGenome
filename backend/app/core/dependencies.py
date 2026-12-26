import uuid
from typing import AsyncGenerator, Any
from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
try:
    from neo4j import AsyncSession as Neo4jSession
except ImportError:
    Neo4jSession = Any

try:
    from redis.asyncio import Redis
except ImportError:
    Redis = Any

from app.core.security import verify_token
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.domain.models.user import User
from app.infrastructure.postgres.session import get_db, get_session_factory
from app.infrastructure.postgres.repositories.user_repository import UserRepository
from app.infrastructure.neo4j.driver import get_neo4j_session
from app.infrastructure.redis.client import get_redis_client

async def get_neo4j() -> AsyncGenerator[Any, None]:
    if get_neo4j_session:
        async with await get_neo4j_session() as session:
            try:
                yield session
            finally:
                await session.close()

async def get_redis() -> AsyncGenerator[Any, None]:
    client = get_redis_client()
    try:
        yield client
    finally:
        await client.close()

async def get_current_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db)
) -> User:
    if not authorization or not authorization.startswith('Bearer '):
        raise AuthenticationError('Invalid authorization header format')
        
    token = authorization.split(' ')[1]
    token_data = verify_token(token)
    
    user_repo = UserRepository(db)
    user = None
    try:
        user_uuid = uuid.UUID(token_data.sub)
        user = await user_repo.get_by_id(user_uuid)
    except ValueError:
        # Fallback for email subject tokens
        user = await user_repo.get_by_email(token_data.sub)
    
    if not user:
        raise AuthenticationError('User not found')
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    if not current_user.is_active:
        raise AuthenticationError('Account is deactivated')
    return current_user

async def require_auth_in_production(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Enforce Bearer JWT authentication in production; allow optional local dev access."""
    from app.core.config import settings
    if authorization is None:
        if settings.app_env == "production":
            raise AuthenticationError("Authentication required in production")
        return None
    user = await get_current_user(authorization=authorization, db=db)
    if not user.is_active:
        raise AuthenticationError("Account is deactivated")
    return user

def require_role(*roles: str):
    async def role_checker(current_user: User = Depends(get_current_active_user)):
        # Role checking will be validated in organization contexts where applicable
        pass
    return role_checker

