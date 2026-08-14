from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import SymbolType, LanguageCode

class SymbolResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_version_id: uuid.UUID
    file_id: uuid.UUID
    name: str
    qualified_name: str
    symbol_type: SymbolType
    language: LanguageCode
    start_line: int
    end_line: int
    start_column: int
    end_column: int
    visibility: str | None
    signature: str | None
    complexity: int | None
    is_test: bool
    metadata_: dict[str, Any] | None

class SymbolSearchRequest(BaseModel):
    query: str
    repository_version_id: uuid.UUID | None = None
    symbol_type: SymbolType | None = None
    language: LanguageCode | None = None
    limit: int = 50
    offset: int = 0
