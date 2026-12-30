from typing import List, Dict, Any
from app.analysis.risk.models import RiskSummary, RiskExplanation, RiskFindingData
from app.analysis.risk.policy import RiskPolicy
from app.analysis.risk.rules import RiskRuleEngine

class RiskCalculator:
    def __init__(self, policy: RiskPolicy, rule_engine: RiskRuleEngine):
        self.policy = policy
        self.rule_engine = rule_engine

    def calculate_risk(self, target_id: str, target_type: str, metrics: Dict[str, float]) -> RiskSummary:
        findings: List[RiskFindingData] = []
        
        complexity = metrics.get("complexity", 0.0)
        churn = metrics.get("churn", 0.0)
        fan_in = int(metrics.get("fan_in", 0.0))
        fan_out = int(metrics.get("fan_out", 0.0))
        centrality = metrics.get("centrality", 0.0)
        coverage = max(0.0, min(1.0, float(metrics.get("test_coverage", 1.0))))

        findings.extend(self.rule_engine.evaluate_complexity(target_id, target_type, complexity))
        findings.extend(self.rule_engine.evaluate_churn(target_id, target_type, churn))
        findings.extend(self.rule_engine.evaluate_coupling(target_id, target_type, fan_in, fan_out))
        if "test_coverage" in metrics:
            findings.extend(self.rule_engine.evaluate_coverage(target_id, target_type, coverage))

        weights = self.policy.get_weights()

        factors = {
            "complexity": min(100.0, max(0.0, complexity * 5.0)) * weights.get("complexity", 0.0),
            "coupling": min(100.0, max(0.0, (fan_in + fan_out) * 5.0)) * weights.get("coupling", 0.0),
            "churn": min(100.0, max(0.0, churn * 10.0)) * weights.get("churn", 0.0),
            "centrality": min(100.0, max(0.0, centrality * 100.0)) * weights.get("centrality", 0.0),
            "test_gap": max(0.0, 100.0 - (coverage * 100.0)) * weights.get("test_gap", 0.0)
        }

        base_score = sum(factors.values())
        total_impact = sum(f.score_impact for f in findings)
        overall_score = max(0.0, min(100.0, base_score + total_impact))

        explanation = RiskExplanation(
            base_score=base_score,
            factors=factors,
            details=f"Calculated risk based on {len(findings)} findings and base factors."
        )

        return RiskSummary(
            target_id=target_id,
            target_type=target_type,
            overall_risk_score=overall_score,
            explanations=explanation,
            findings=findings
        )
