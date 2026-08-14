from pydantic import BaseModel, ConfigDict
from typing import Any

class PaginatedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    items: list[Any]
    total: int
    page: int
    page_size: int
    has_next: bool

class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    detail: str | None = None

class ErrorResponse(BaseModel):
    error: ErrorDetail
