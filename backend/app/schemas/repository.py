from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from datetime import datetime
import uuid
from typing import Annotated, Optional
from app.domain.enums import SourceType

class RepositoryCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    project_id: Optional[uuid.UUID] = None
    source_type: SourceType = SourceType.GITHUB
    source_url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1024)]
    branch: Optional[str] = Field(default=None, max_length=255)

    @field_validator("source_type")
    @classmethod
    def remote_source_only(cls, value: SourceType) -> SourceType:
        if value not in (SourceType.GITHUB, SourceType.GITLAB, SourceType.BITBUCKET):
            raise ValueError("Connect a remote repository or use the ZIP upload endpoint")
        return value

    @field_validator("source_url")
    @classmethod
    def validate_source(cls, value: str) -> str:
        parsed = urlsplit(value)
        if (
            not value.startswith("https://")
            or parsed.port not in (None, 443)
            or "?" in value or "#" in value
            or not parsed.hostname
            or parsed.username is not None
            or not parsed.path.strip("/")
            or "\\" in value
            or any(c.isspace() or ord(c) < 32 for c in value)
        ):
            raise ValueError("Use an HTTPS repository URL without credentials, query or fragment")
        return value


class RepositoryStats(BaseModel):
    last_indexed_at: datetime | None = None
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
    branch: str | None = None
    source_type: SourceType | None = None
    stats: RepositoryStats | None = None

