from datetime import datetime
from heapq import heappop, heappush
from math import ceil
from threading import Lock
from typing import Annotated
import time
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.audit_service import AuditService
from app.core.config import settings
from app.core.dependencies import get_current_active_user, User
from app.core.exceptions import AuthenticationError
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    verify_token,
)
from app.infrastructure.postgres.repositories.user_repository import UserRepository
from app.infrastructure.postgres.session import get_db

router = APIRouter()

# Local fallback when running without Redis. Never evict live revocations.
_REVOKED_TOKENS: set[str] = set()
_revocation_expiries: list[tuple[float, str]] = []
_revocation_lock = Lock()


async def _revoke_token_jti(jti: str, exp_dt: datetime) -> bool:
    """Claim a refresh token once. Concurrent rotations must have only one winner."""
    from app.infrastructure.redis.client import get_redis_client

    expires = exp_dt.timestamp()
    ttl = ceil(expires - time.time())
    if ttl <= 0:
        return False
    try:
        client = get_redis_client()
        if client is not None:
            return bool(await client.set(f"revoked_jti:{jti}", "1", ex=ttl, nx=True))
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Session storage unavailable") from exc
    if settings.redis.url:
        raise HTTPException(status_code=503, detail="Session storage unavailable")

    # Only the single-process, Redis-free setup uses local revocations.
    with _revocation_lock:
        now = time.time()
        while _revocation_expiries and _revocation_expiries[0][0] <= now:
            _, key = heappop(_revocation_expiries)
            _REVOKED_TOKENS.discard(key)
        if expires <= now or jti in _REVOKED_TOKENS:
            return False
        _REVOKED_TOKENS.add(jti)
        heappush(_revocation_expiries, (expires, jti))
        return True


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshTokenRequest(BaseModel):
    refresh_token: str


@router.post("/register")
async def register(user_in: UserCreate, db: AsyncSession = Depends(get_db)) -> dict[str, str | None]:
    normalized_email = str(user_in.email).strip().lower()
    user_repo = UserRepository(db)
    if await user_repo.email_exists(normalized_email):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered")

    hashed_pwd = hash_password(user_in.password)
    try:
        user = await user_repo.create_user(
            email=normalized_email,
            hashed_password=hashed_pwd,
            full_name=user_in.full_name,
        )
        await AuditService(db).create_audit_log(
            "auth.register",
            {"email": user.email},
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
        )
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Email already registered") from exc
    return {"id": str(user.id), "email": user.email, "full_name": user.full_name}


@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    normalized_email = str(credentials.email).strip().lower()
    user_repo = UserRepository(db)
    user = await user_repo.get_by_email(normalized_email)
    if not user or not user.hashed_password or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

    await user_repo.update_last_login(user.id)
    await AuditService(db).create_audit_log(
        "auth.login",
        {"email": user.email},
        user_id=user.id,
        resource_type="user",
        resource_id=str(user.id),
    )
    await db.commit()

    access_token = create_access_token(subject=str(user.id))
    refresh_token = create_refresh_token(subject=str(user.id))
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}


@router.post("/refresh", response_model=TokenResponse)
async def refresh(refresh_req: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    try:
        token_data = verify_token(refresh_req.refresh_token)
        if token_data.type != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")

        user_repo = UserRepository(db)
        user = await user_repo.get_by_id(uuid.UUID(token_data.sub))
        if not user:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
        if not user.is_active:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is deactivated")

        if not await _revoke_token_jti(token_data.jti, token_data.exp):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked")

        access_token = create_access_token(subject=str(user.id))
        new_refresh_token = create_refresh_token(subject=str(user.id))
        return {"access_token": access_token, "refresh_token": new_refresh_token, "token_type": "bearer"}
    except HTTPException:
        raise
    except (AuthenticationError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token") from exc


@router.post("/logout")
async def logout(refresh_req: RefreshTokenRequest, db: AsyncSession = Depends(get_db)) -> dict[str, str | bool]:
    try:
        token_data = verify_token(refresh_req.refresh_token)
        if token_data.type != "refresh":
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
        await _revoke_token_jti(token_data.jti, token_data.exp)
        user_uuid = None
        try:
            user_uuid = uuid.UUID(token_data.sub)
        except ValueError:
            pass
        await AuditService(db).create_audit_log(
            "auth.logout",
            {"jti_revoked": True},
            user_id=user_uuid,
            resource_type="user",
            resource_id=str(user_uuid) if user_uuid else None,
        )
        await db.commit()
    except HTTPException:
        raise
    except AuthenticationError:
        # Still allow idempotent logout when token is already expired/invalid
        return {"message": "Logged out successfully", "revoked": False}
    return {"message": "Logged out successfully", "revoked": True}


@router.get("/me")
async def me(current_user: User = Depends(get_current_active_user)) -> dict[str, str | None]:
    return {"id": str(current_user.id), "email": current_user.email, "full_name": current_user.full_name}
