from typing import Any
import uuid
from typing import Dict, List, Optional
from app.analysis.callgraph.models import CallGraph, CallGraphNode, CallGraphEdge

class CallGraphBuilder:
    def __init__(self) -> None:
        pass

    async def build(self, relations: List[Dict[str, Any]], symbols: Dict[uuid.UUID, Dict[str, Any]]) -> CallGraph:
        graph = CallGraph()
        
        for symbol_id, symbol_data in symbols.items():
            graph.nodes[symbol_id] = CallGraphNode(
                symbol_id=symbol_id,
                file_path=symbol_data.get("file_path", ""),
                symbol_name=symbol_data.get("name", ""),
                symbol_type=symbol_data.get("type", "unknown")
            )

        for relation in relations:
            caller_id = relation.get("caller_id")
            callee_id = relation.get("callee_id")
            if not caller_id or not callee_id:
                continue

            confidence = 1.0
            resolution = "STATIC"

            # Check if direct match or ambiguous
            if relation.get("is_ambiguous", False):
                confidence = 0.5
                resolution = "DYNAMIC_HEURISTIC"

            graph.edges.append(CallGraphEdge(
                caller_id=caller_id,
                callee_id=callee_id,
                file_path=relation.get("file_path", ""),
                line_number=relation.get("line_number", 0),
                confidence=confidence,
                resolution=resolution
            ))
            
        return graph
