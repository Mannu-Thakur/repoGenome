from pydantic import BaseModel, ConfigDict
from typing import Any
import uuid
from app.domain.enums import FindingType, RiskLevel

class RiskFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_version_id: uuid.UUID
    finding_type: FindingType
    severity: RiskLevel
    score: float
    target_type: str
    target_id: str
    target_name: str
    description: str
    explanation: str
    evidence: dict[str, Any] | None
    recommendations: dict[str, Any] | None
    graph_node_id: str | None
    auto_detected: bool

class RiskSummary(BaseModel):
    total_findings: int
    critical: int
    high: int
    medium: int
    low: int
    top_findings: list[RiskFindingResponse]
