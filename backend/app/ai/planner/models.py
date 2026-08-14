import uuid
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

class QueryType(str, Enum):
    ARCHITECTURE = "ARCHITECTURE"
    IMPACT = "IMPACT"
    DEPENDENCY = "DEPENDENCY"
    GIT = "GIT"
    RISK = "RISK"
    CODE = "CODE"
    UNKNOWN = "UNKNOWN"

class IntentClassification(BaseModel):
    model_config = ConfigDict(frozen=True)
    query_type: QueryType
    symbols: List[str] = Field(default_factory=list)
    files: List[str] = Field(default_factory=list)
    apis: List[str] = Field(default_factory=list)

class RetrievalStrategy(str, Enum):
    GRAPH_ONLY = "GRAPH_ONLY"
    CODE_ONLY = "CODE_ONLY"
    VECTOR_ONLY = "VECTOR_ONLY"
    HYBRID = "HYBRID"

class GraphTraversalParams(BaseModel):
    model_config = ConfigDict(frozen=True)
    max_depth: int = 3
    node_types: List[str] = Field(default_factory=list)
    relationship_types: List[str] = Field(default_factory=list)

class QueryPlan(BaseModel):
    model_config = ConfigDict(frozen=True)
    plan_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    intent: IntentClassification
    strategy: RetrievalStrategy
    graph_params: Optional[GraphTraversalParams] = None
    top_k_vectors: int = 5
    require_git_history: bool = False
