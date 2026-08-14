from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

class GraphPath(BaseModel):
    model_config = ConfigDict(frozen=True)
    nodes: List[str]
    relationships: List[str]

class Evidence(BaseModel):
    model_config = ConfigDict(frozen=True)
    file_path: str
    line_start: Optional[int] = None
    line_end: Optional[int] = None
    content_snippet: str
    graph_path: Optional[GraphPath] = None

class Citation(BaseModel):
    model_config = ConfigDict(frozen=True)
    claim: str
    evidence: List[Evidence] = Field(default_factory=list)
