import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Any, Optional, Set

@dataclass
class ContributorInfo:
    author_name: str
    author_email: str
    commit_count: int
    lines_added: int
    lines_deleted: int

@dataclass
class FileChurn:
    file_path: str
    commit_count: int
    lines_added: int
    lines_deleted: int
    authors: Set[str] = field(default_factory=set)

@dataclass
class CommitData:
    commit_hash: str
    author_name: str
    author_email: str
    message: str
    timestamp: datetime
    files_changed: List[str]

@dataclass
class HotspotScore:
    file_path: str
    churn_score: float
    complexity_score: float
    combined_score: float
