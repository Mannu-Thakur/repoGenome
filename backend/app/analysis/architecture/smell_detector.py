import networkx as nx
from typing import List, Dict, Any, Set
from dataclasses import dataclass
from app.analysis.architecture.algorithms import ArchitectureAlgorithms

@dataclass
class ArchitectureSmell:
    smell_type: str
    node: str
    description: str
    severity: str

class SmellDetector:
    def __init__(self, graph: nx.DiGraph, algorithms: ArchitectureAlgorithms):
        self.graph = graph
        self.algorithms = algorithms

    def detect_god_classes(self, fan_in_threshold: int = 15, fan_out_threshold: int = 15) -> List[ArchitectureSmell]:
        smells = []
        fan_in = self.algorithms.compute_fan_in()
        fan_out = self.algorithms.compute_fan_out()
        
        for node in self.graph.nodes():
            if fan_in.get(node, 0) > fan_in_threshold and fan_out.get(node, 0) > fan_out_threshold:
                smells.append(ArchitectureSmell(
                    smell_type="God Class",
                    node=node,
                    description=f"Node {node} has high fan-in ({fan_in[node]}) and high fan-out ({fan_out[node]}).",
                    severity="High"
                ))
        return smells

    def detect_high_fan_out(self, threshold: int = 20) -> List[ArchitectureSmell]:
        smells = []
        fan_out = self.algorithms.compute_fan_out()
        for node, val in fan_out.items():
            if val > threshold:
                smells.append(ArchitectureSmell(
                    smell_type="High Fan-out",
                    node=node,
                    description=f"Node {node} depends on too many components ({val}).",
                    severity="Medium"
                ))
        return smells

    def detect_high_fan_in(self, threshold: int = 20) -> List[ArchitectureSmell]:
        smells = []
        fan_in = self.algorithms.compute_fan_in()
        for node, val in fan_in.items():
            if val > threshold:
                smells.append(ArchitectureSmell(
                    smell_type="High Fan-in",
                    node=node,
                    description=f"Node {node} is depended upon by too many components ({val}).",
                    severity="Medium"
                ))
        return smells

    def detect_circular_dependencies(self) -> List[ArchitectureSmell]:
        smells = []
        cycles = self.algorithms.find_strongly_connected_components()
        for cycle in cycles:
            cycle_str = " -> ".join(sorted(cycle))
            for node in cycle:
                smells.append(ArchitectureSmell(
                    smell_type="Circular Dependency",
                    node=node,
                    description=f"Node {node} is involved in a dependency cycle: {cycle_str}",
                    severity="High"
                ))
        return smells

    def detect_dead_modules(self) -> List[ArchitectureSmell]:
        smells = []
        fan_in = self.algorithms.compute_fan_in()
        for node in self.graph.nodes():
            if fan_in.get(node, 0) == 0 and self.graph.out_degree(node) > 0:
                smells.append(ArchitectureSmell(
                    smell_type="Dead Module",
                    node=node,
                    description=f"Node {node} is never called by other components (zero fan-in) but depends on others.",
                    severity="Low"
                ))
        return smells

    def detect_unstable_modules(self) -> List[ArchitectureSmell]:
        smells = []
        fan_in = self.algorithms.compute_fan_in()
        fan_out = self.algorithms.compute_fan_out()
        for node in self.graph.nodes():
            fi = fan_in.get(node, 0)
            fo = fan_out.get(node, 0)
            if (fi + fo) > 0:
                instability = fo / float(fi + fo)
                if instability > 0.8 and fi > 0:
                    smells.append(ArchitectureSmell(
                        smell_type="Unstable Module",
                        node=node,
                        description=f"Node {node} is highly unstable (I={instability:.2f}).",
                        severity="Medium"
                    ))
        return smells

    def run_all(self) -> List[ArchitectureSmell]:
        smells = []
        smells.extend(self.detect_god_classes())
        smells.extend(self.detect_high_fan_out())
        smells.extend(self.detect_high_fan_in())
        smells.extend(self.detect_circular_dependencies())
        smells.extend(self.detect_dead_modules())
        smells.extend(self.detect_unstable_modules())
        return smells
