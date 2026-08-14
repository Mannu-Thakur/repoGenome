from fastapi import APIRouter, Depends, HTTPException, status
import uuid
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete
from app.infrastructure.postgres.session import get_db
from app.core.dependencies import get_current_active_user, User
from app.core.security import generate_api_key
from app.domain.models import ApiKey

router = APIRouter()

class UserUpdate(BaseModel):
    full_name: str | None = None

class APIKeyResponse(BaseModel):
    id: str
    raw_key: str

@router.get("/me")
async def get_my_profile(current_user: User = Depends(get_current_active_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name
    }

@router.patch("/me")
async def update_my_profile(
    profile_update: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    if profile_update.full_name:
        current_user.full_name = profile_update.full_name
        db.add(current_user)
        await db.commit()
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name
    }

@router.post("/me/api-keys", response_model=APIKeyResponse)
async def create_api_key(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    raw_key, hashed_key = generate_api_key()
    key_id = uuid.uuid4()
    api_key_obj = ApiKey(
        id=key_id,
        user_id=current_user.id,
        key_hash=hashed_key,
        name="Default API Key"
    )
    db.add(api_key_obj)
    await db.commit()
    return {"id": str(key_id), "raw_key": raw_key}

@router.get("/me/api-keys")
async def list_api_keys(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(ApiKey).where(ApiKey.user_id == current_user.id)
    result = await db.execute(stmt)
    keys = result.scalars().all()
    return [
        {
            "id": str(k.id),
            "name": k.name,
            "created_at": k.created_at.isoformat() if hasattr(k, 'created_at') and k.created_at else "2026-08-13T00:00:00Z"
        }
        for k in keys
    ]

@router.delete("/me/api-keys/{key_id}")
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        k_uuid = uuid.UUID(key_id)
        stmt = delete(ApiKey).where(ApiKey.id == k_uuid, ApiKey.user_id == current_user.id)
        await db.execute(stmt)
        await db.commit()
    except ValueError:
        pass
    return {"message": "API key revoked"}
