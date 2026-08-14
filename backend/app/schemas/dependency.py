from pydantic import BaseModel, ConfigDict
import uuid

class DependencyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    source_symbol_id: uuid.UUID
    target_symbol_id: uuid.UUID
    relationship_type: str

class DependencyQueryParams(BaseModel):
    repository_version_id: uuid.UUID
    symbol_id: uuid.UUID | None = None
    relationship_type: str | None = None
    limit: int = 50
