from typing import List, Dict, Any
from app.analysis.risk.models import RiskFindingData
from app.domain.enums.finding_type import FindingType

class RiskRuleEngine:
    def __init__(self, thresholds: Dict[str, float] | None = None) -> None:
        self.thresholds = thresholds or {
            "complexity_threshold": 20.0,
            "churn_threshold": 10.0,
            "coupling_threshold": 15.0,
            "coverage_min_threshold": 0.6,
        }

    def evaluate_complexity(self, target_id: str, target_type: str, complexity_score: float) -> List[RiskFindingData]:
        findings = []
        if complexity_score > self.thresholds["complexity_threshold"]:
            findings.append(RiskFindingData(
                finding_id=f"comp_{target_id}",
                finding_type=FindingType.EXCESSIVE_COMPLEXITY.value,
                target_id=target_id,
                target_type=target_type,
                severity="HIGH",
                description=f"{target_type} {target_id} has extremely high complexity.",
                score_impact=20.0
            ))
        return findings

    def evaluate_churn(self, target_id: str, target_type: str, churn_score: float) -> List[RiskFindingData]:
        findings = []
        if churn_score > self.thresholds["churn_threshold"]:
            findings.append(RiskFindingData(
                finding_id=f"churn_{target_id}",
                finding_type=FindingType.ARCHITECTURE_HOTSPOT.value,
                target_id=target_id,
                target_type=target_type,
                severity="MEDIUM",
                description=f"{target_type} {target_id} changes frequently.",
                score_impact=15.0
            ))
        return findings

    def evaluate_coupling(self, target_id: str, target_type: str, fan_in: int, fan_out: int) -> List[RiskFindingData]:
        findings = []
        if fan_in + fan_out > self.thresholds["coupling_threshold"]:
            findings.append(RiskFindingData(
                finding_id=f"coup_{target_id}",
                finding_type=FindingType.HIGH_COUPLING.value,
                target_id=target_id,
                target_type=target_type,
                severity="MEDIUM",
                description=f"{target_type} {target_id} has high coupling (fan-in: {fan_in}, fan-out: {fan_out}).",
                score_impact=10.0
            ))
        return findings

    def evaluate_coverage(self, target_id: str, target_type: str, coverage: float) -> List[RiskFindingData]:
        findings = []
        if coverage < self.thresholds["coverage_min_threshold"]:
            findings.append(RiskFindingData(
                finding_id=f"cov_{target_id}",
                finding_type=FindingType.LOW_TEST_COVERAGE.value,
                target_id=target_id,
                target_type=target_type,
                severity="HIGH",
                description=f"{target_type} {target_id} has dangerously low test coverage ({coverage*100:.1f}%).",
                score_impact=25.0
            ))
        return findings
