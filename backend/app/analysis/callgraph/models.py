import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional

@dataclass
class CallGraphNode:
    symbol_id: uuid.UUID
    file_path: str
    symbol_name: str
    symbol_type: str

@dataclass
class CallGraphEdge:
    caller_id: uuid.UUID
    callee_id: uuid.UUID
    file_path: str
    line_number: int
    confidence: float
    resolution: str

@dataclass
class CallGraph:
    nodes: Dict[uuid.UUID, CallGraphNode] = field(default_factory=dict)
    edges: List[CallGraphEdge] = field(default_factory=list)
