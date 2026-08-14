import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

@dataclass
class AffectedComponent:
    node_id: str
    node_type: str
    impact_score: float
    path_from_target: List[str]
    criticality: float

@dataclass
class TestImpact:
    test_id: str
    test_file_path: str
    target_node: str
    confidence: float

@dataclass
class BlastRadius:
    total_affected_nodes: int
    max_depth: int
    components: List[AffectedComponent]

@dataclass
class ImpactResult:
    target_id: str
    blast_radius: BlastRadius
    affected_apis: List[AffectedComponent]
    affected_db_tables: List[AffectedComponent]
    affected_tests: List[TestImpact]
    total_impact_score: float
