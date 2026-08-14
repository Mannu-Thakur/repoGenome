from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid

class ImpactAnalysisRequest(BaseModel):
    target_type: str
    target_id: str
    max_depth: int = 5

class ImpactAnalysisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    score: float
    confidence: float
    affected_components: list[dict[str, Any]]
    affected_apis: list[dict[str, Any]]
    affected_tests: list[dict[str, Any]]
    graph_paths: list[dict[str, Any]]
    risk_factors: list[dict[str, Any]]
