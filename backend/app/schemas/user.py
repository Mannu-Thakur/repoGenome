from pydantic import BaseModel, ConfigDict, EmailStr
from datetime import datetime
import uuid

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    email: EmailStr
    full_name: str | None
    is_active: bool
    is_superuser: bool
    github_username: str | None
    created_at: datetime
    updated_at: datetime

class UserUpdateRequest(BaseModel):
    full_name: str | None = None
    password: str | None = None

class ApiKeyCreateRequest(BaseModel):
    name: str

class ApiKeyCreateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    key: str  # Only returned once on creation
    expires_at: datetime | None
    created_at: datetime

class ApiKeyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime
