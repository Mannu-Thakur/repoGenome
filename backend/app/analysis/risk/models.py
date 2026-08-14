import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime

@dataclass
class RiskFindingData:
    finding_id: str
    finding_type: str
    target_id: str
    target_type: str
    severity: str
    description: str
    score_impact: float

@dataclass
class RiskExplanation:
    base_score: float
    factors: Dict[str, float]
    details: str

@dataclass
class RiskSummary:
    target_id: str
    target_type: str
    overall_risk_score: float
    explanations: RiskExplanation
    findings: List[RiskFindingData]
    computed_at: datetime = field(default_factory=datetime.utcnow)
