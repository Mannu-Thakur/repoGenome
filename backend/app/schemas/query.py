from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import QueryType

class QueryRequest(BaseModel):
    question: str
    session_id: uuid.UUID | None = None
    query_type: QueryType = QueryType.GENERAL

class QueryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    answer: str
    confidence: float
    sources: list[dict[str, Any]]
    graph_paths: list[dict[str, Any]]
    uncertainties: list[str]
    token_usage: dict[str, int]
