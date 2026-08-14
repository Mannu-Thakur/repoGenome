import networkx as nx
from typing import List, Dict, Set
from app.analysis.impact.models import TestImpact

class TestImpactFinder:
    def __init__(self, graph: nx.DiGraph):
        self.graph = graph

    def find_affected_tests(self, target_node: str, test_nodes: List[str]) -> List[TestImpact]:
        affected_tests: List[TestImpact] = []
        
        target_basename = target_node.split('.')[-1].lower()
        if target_basename.endswith('service'):
            target_basename = target_basename[:-7]
            
        for test_node in test_nodes:
            if self.graph.has_edge(test_node, target_node):
                edge_data = self.graph[test_node][target_node]
                if edge_data.get('type') == 'TESTS':
                    affected_tests.append(TestImpact(
                        test_id=test_node,
                        test_file_path=self.graph.nodes[test_node].get('file_path', test_node),
                        target_node=target_node,
                        confidence=1.0
                    ))
                    continue
                    
            test_basename = test_node.split('.')[-1].lower()
            if target_basename in test_basename:
                affected_tests.append(TestImpact(
                    test_id=test_node,
                    test_file_path=self.graph.nodes[test_node].get('file_path', test_node),
                    target_node=target_node,
                    confidence=0.8
                ))
                
        return affected_tests
