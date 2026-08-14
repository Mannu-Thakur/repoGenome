from pydantic import BaseModel, ConfigDict
from datetime import datetime
import uuid
from app.domain.enums import MemberRole

class OrganizationCreate(BaseModel):
    name: str
    slug: str

class OrganizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    name: str
    slug: str
    created_at: datetime
    updated_at: datetime

class MemberInvite(BaseModel):
    email: str
    role: MemberRole

class MemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    user_id: uuid.UUID
    organization_id: uuid.UUID
    role: MemberRole
    created_at: datetime
