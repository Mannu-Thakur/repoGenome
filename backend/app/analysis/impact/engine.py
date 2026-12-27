from collections import deque
import networkx as nx
from typing import List, Dict, Set, Tuple, Optional
from app.analysis.impact.models import ImpactResult, BlastRadius, AffectedComponent, TestImpact


class ImpactAnalysisEngine:
    def __init__(self, graph: nx.DiGraph, criticality_map: Optional[Dict[str, float]] = None):
        self.graph = graph
        self.criticality_map = criticality_map or {}

    def analyze_impact(self, target_node: str, max_depth: int = 5) -> ImpactResult:
        safe_depth = max(0, int(max_depth))
        if target_node not in self.graph:
            return ImpactResult(
                target_id=target_node,
                blast_radius=BlastRadius(total_affected_nodes=0, max_depth=safe_depth, components=[]),
                affected_apis=[],
                affected_db_tables=[],
                affected_tests=[],
                total_impact_score=0.0
            )

        affected_nodes: Dict[str, Tuple[List[str], float]] = {}
        queue = deque([(target_node, [target_node], 1.0)])
        visited = {target_node}

        while queue:
            current_node, path, confidence = queue.popleft()
            if len(path) - 1 >= safe_depth:
                continue

            for neighbor in self.graph.predecessors(current_node):
                if neighbor not in visited:
                    visited.add(neighbor)
                    raw_weight = self.graph[neighbor][current_node].get('weight', 1.0)
                    try:
                        edge_weight = float(raw_weight)
                    except (TypeError, ValueError):
                        edge_weight = 1.0
                    new_confidence = max(0.1, min(1.0, confidence * (1.0 / max(1.0, edge_weight))))
                    new_path = path + [neighbor]
                    affected_nodes[neighbor] = (new_path, new_confidence)
                    queue.append((neighbor, new_path, new_confidence))

        components: List[AffectedComponent] = []
        affected_apis: List[AffectedComponent] = []
        affected_db_tables: List[AffectedComponent] = []
        total_impact_score = 0.0

        for node, (path, confidence) in affected_nodes.items():
            criticality = self.criticality_map.get(node, 1.0)
            impact_score = criticality * confidence
            total_impact_score += impact_score
            
            node_type = self.graph.nodes[node].get('type', 'Unknown')
            
            comp = AffectedComponent(
                node_id=node,
                node_type=node_type,
                impact_score=impact_score,
                path_from_target=path,
                criticality=criticality
            )
            components.append(comp)
            
            if node_type.lower() == 'api':
                affected_apis.append(comp)
            elif node_type.lower() in ('db_table', 'database'):
                affected_db_tables.append(comp)

        blast_radius = BlastRadius(
            total_affected_nodes=len(components),
            max_depth=safe_depth,
            components=components
        )
        
        return ImpactResult(
            target_id=target_node,
            blast_radius=blast_radius,
            affected_apis=affected_apis,
            affected_db_tables=affected_db_tables,
            affected_tests=[],
            total_impact_score=total_impact_score
        )
