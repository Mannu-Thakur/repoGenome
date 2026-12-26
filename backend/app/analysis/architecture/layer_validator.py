import re
from typing import List, Dict, Tuple
from dataclasses import dataclass

_SEGMENT_SPLIT_RE = re.compile(r"[/\\:._\-]+")


@dataclass
class LayerViolation:
    source_layer: str
    target_layer: str
    source_node: str
    target_node: str
    description: str


class LayerValidator:
    def __init__(self, layer_config: Dict[str, List[str]]):
        self.layer_config = layer_config
        self.layer_indices: Dict[str, int] = {}
        for idx, layer in enumerate(layer_config.keys()):
            self.layer_indices[layer] = idx

    def identify_layer(self, node_name: str) -> str:
        segments = {seg for seg in _SEGMENT_SPLIT_RE.split(node_name.lower()) if seg}
        for layer in self.layer_config.keys():
            layer_tokens = [tok for tok in _SEGMENT_SPLIT_RE.split(layer.lower()) if tok]
            if layer_tokens and all(tok in segments for tok in layer_tokens):
                return layer
        return "Unknown"

    def validate_dependencies(self, dependencies: List[Tuple[str, str]]) -> List[LayerViolation]:
        violations: List[LayerViolation] = []
        seen_edges: set[Tuple[str, str]] = set()
        for source, target in dependencies:
            edge_key = (source, target)
            if edge_key in seen_edges:
                continue
            seen_edges.add(edge_key)

            source_layer = self.identify_layer(source)
            target_layer = self.identify_layer(target)

            if source_layer == "Unknown" or target_layer == "Unknown":
                continue

            allowed_targets = self.layer_config.get(source_layer, [])
            if target_layer not in allowed_targets and source_layer != target_layer:
                violations.append(
                    LayerViolation(
                        source_layer=source_layer,
                        target_layer=target_layer,
                        source_node=source,
                        target_node=target,
                        description=f"{source_layer} layer node {source} illegally depends on {target_layer} layer node {target}"
                    )
                )
        return violations
