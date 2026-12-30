import networkx as nx
from typing import List, Dict, Any, Set, Tuple
from networkx.algorithms.community import greedy_modularity_communities

class ArchitectureAlgorithms:
    def __init__(self, graph: nx.DiGraph):
        self.graph = graph

    def compute_degree_centrality(self) -> Dict[str, float]:
        centrality: Dict[str, float] = nx.degree_centrality(self.graph)
        return centrality
        
    def compute_in_degree_centrality(self) -> Dict[str, float]:
        centrality: Dict[str, float] = nx.in_degree_centrality(self.graph)
        return centrality
        
    def compute_out_degree_centrality(self) -> Dict[str, float]:
        centrality: Dict[str, float] = nx.out_degree_centrality(self.graph)
        return centrality

    def compute_betweenness_centrality(self) -> Dict[str, float]:
        centrality: Dict[str, float] = nx.betweenness_centrality(self.graph)
        return centrality

    def find_strongly_connected_components(self) -> List[Set[str]]:
        return [c for c in nx.strongly_connected_components(self.graph) if len(c) > 1]

    def detect_communities(self) -> List[Set[str]]:
        if self.graph.number_of_edges() == 0:
            return [{node} for node in self.graph]
        undirected_graph = self.graph.to_undirected()
        communities = greedy_modularity_communities(undirected_graph)
        return [set(c) for c in communities]

    def compute_fan_in(self) -> Dict[str, int]:
        return {node: self.graph.in_degree(node) for node in self.graph.nodes()}

    def compute_fan_out(self) -> Dict[str, int]:
        return {node: self.graph.out_degree(node) for node in self.graph.nodes()}

    def compute_dependency_depth(self, node: str) -> int:
        if node not in self.graph:
            return 0
        depths: Dict[str, int] = nx.single_source_shortest_path_length(self.graph, node)
        if not depths:
            return 0
        return max(depths.values())
