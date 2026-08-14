from pydantic import BaseModel, ConfigDict, HttpUrl
from datetime import datetime
import uuid
from typing import Optional
from app.domain.enums import SourceType

class RepositoryCreate(BaseModel):
    name: str
    project_id: Optional[uuid.UUID] = None
    source_type: Optional[SourceType] = SourceType.GITHUB
    source_url: Optional[str] = "https://github.com/repoGenome/backend"

class RepositoryStats(BaseModel):
    files: int
    symbols: int
    apis: int
    risks: int

class RepositoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    project_id: Optional[uuid.UUID] = None
    name: str
    created_at: datetime
    updated_at: datetime
    stats: RepositoryStats | None = None

