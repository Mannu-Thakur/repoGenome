import hashlib
import uuid
from datetime import datetime, timezone
from collections.abc import AsyncGenerator, Awaitable, Callable
from typing import Any
from fastapi import Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import verify_token
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.domain.models.api_key import ApiKey
from app.domain.models.user import User as User
from app.infrastructure.postgres.session import get_db, get_session_factory
from app.infrastructure.postgres.repositories.user_repository import UserRepository
from app.infrastructure.neo4j.driver import get_neo4j_session
from app.infrastructure.redis.client import get_redis_client

async def get_neo4j() -> AsyncGenerator[Any, None]:
    async with await get_neo4j_session() as session:
        yield session


async def get_redis() -> AsyncGenerator[Any, None]:
    client = get_redis_client()
    yield client

async def _authenticate_api_key(raw_key: str, db: AsyncSession) -> User:
    key_hash = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
    api_key = (
        await db.execute(select(ApiKey).where(ApiKey.key_hash == key_hash))
    ).scalars().first()
    if api_key is None:
        raise AuthenticationError("Invalid API key")
    if api_key.expires_at is not None:
        exp = api_key.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp < datetime.now(timezone.utc):
            raise AuthenticationError("API key expired")
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(api_key.user_id)
    if not user:
        raise AuthenticationError("User not found")
    api_key.last_used_at = datetime.now(timezone.utc)
    db.add(api_key)
    await db.flush()
    return user

async def get_current_user(
    authorization: str | None = Header(default=None),
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db)
) -> User:
    if x_api_key and x_api_key.strip():
        return await _authenticate_api_key(x_api_key.strip(), db)

    if not authorization or not authorization.startswith('Bearer '):
        raise AuthenticationError('Invalid authorization header format')

    parts = authorization.split(' ', 1)
    token = parts[1].strip() if len(parts) == 2 else ''
    if not token:
        raise AuthenticationError('Missing bearer token')

    if token.startswith('rg_'):
        return await _authenticate_api_key(token, db)

    token_data = verify_token(token)
    if token_data.type != "access":
        raise AuthenticationError("Access token required")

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
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Enforce Bearer JWT or API key authentication in production; allow optional local dev access."""
    from app.core.config import settings
    if authorization is None and not x_api_key:
        if settings.app_env != "development":
            raise AuthenticationError("Authentication required in production")
        return None
    user = await get_current_user(authorization=authorization, x_api_key=x_api_key, db=db)
    if not user.is_active:
        raise AuthenticationError("Account is deactivated")
    return user

def require_role(*roles: str) -> Callable[..., Awaitable[User]]:
    allowed = {r.strip().lower() for r in roles if r}
    async def role_checker(
        organization_id: uuid.UUID | None = None,
        current_user: User = Depends(get_current_active_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if current_user.is_superuser:
            return current_user
        if not allowed:
            return current_user
        if organization_id is None:
            raise AuthorizationError("Organization context required for role check")
        from app.infrastructure.postgres.repositories.organization_repository import OrganizationRepository
        role = await OrganizationRepository(db).get_user_role(organization_id, current_user.id)
        role_val = role.value.lower() if role is not None and hasattr(role, "value") else (str(role).lower() if role else None)
        if role_val not in allowed:
            raise AuthorizationError(f"Insufficient role; requires one of: {', '.join(sorted(allowed))}")
        return current_user
    return role_checker


async def get_accessible_org_ids(db: AsyncSession, user: User) -> set[uuid.UUID]:
    from app.infrastructure.postgres.repositories.organization_repository import OrganizationRepository
    orgs = await OrganizationRepository(db).list_by_user(user.id)
    return {org.id for org in orgs}


async def ensure_project_access(
    db: AsyncSession,
    project_id: uuid.UUID,
    current_user: User | None,
    allowed_roles: set[str] | None = None,
) -> None:
    if current_user is None:
        raise AuthenticationError("Sign in to access this project")
    from app.domain.models import Project
    project = (await db.execute(select(Project).where(Project.id == project_id))).scalars().first()
    if project is None:
        raise NotFoundError(f"Project '{project_id}' not found")
    if current_user.is_superuser:
        return
    from app.infrastructure.postgres.repositories.organization_repository import OrganizationRepository
    role = await OrganizationRepository(db).get_user_role(project.organization_id, current_user.id)
    if role is None:
        raise AuthorizationError("Not a member of this project's organization")
    if allowed_roles is not None:
        role_val = role.value.lower() if hasattr(role, "value") else str(role).lower()
        normalized = {r.lower() for r in allowed_roles}
        if role_val not in normalized:
            raise AuthorizationError(f"Insufficient role; requires one of: {', '.join(sorted(normalized))}")


async def ensure_repository_access(
    db: AsyncSession,
    repository_id: uuid.UUID,
    current_user: User | None,
    allowed_roles: set[str] | None = None,
) -> None:
    """Guests can use unscoped development repositories only."""
    from app.domain.models import Repository
    repo = (
        await db.execute(
            select(Repository).where(Repository.id == repository_id, Repository.deleted_at.is_(None))
        )
    ).scalars().first()
    if repo is None:
        raise NotFoundError(f"Repository '{repository_id}' not found")
    if current_user is not None and current_user.is_superuser:
        return
    if repo.project_id is None:
        from app.core.config import settings
        if settings.app_env != "development":
            raise AuthorizationError("Repository requires a project assignment")
        return
    await ensure_project_access(db, repo.project_id, current_user, allowed_roles=allowed_roles)

