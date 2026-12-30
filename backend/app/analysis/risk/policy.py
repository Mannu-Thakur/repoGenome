from typing import Dict

class RiskPolicy:
    def __init__(self) -> None:
        self.complexity_weight: float = 0.25
        self.coupling_weight: float = 0.25
        self.churn_weight: float = 0.20
        self.centrality_weight: float = 0.15
        self.test_gap_weight: float = 0.15

    def get_weights(self) -> Dict[str, float]:
        return {
            "complexity": self.complexity_weight,
            "coupling": self.coupling_weight,
            "churn": self.churn_weight,
            "centrality": self.centrality_weight,
            "test_gap": self.test_gap_weight
        }
