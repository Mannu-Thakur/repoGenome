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
    lines_added: int = 0
    lines_deleted: int = 0
    authors: Set[str] = field(default_factory=set)
    author_count: int = 0
    primary_author: Optional[str] = None
    primary_author_pct: float = 0.0
    bug_fix_commit_count: int = 0

@dataclass
class CommitData:
    commit_hash: str
    author_name: str
    author_email: str
    message: str
    timestamp: datetime
    files_changed: List[str]
    short_sha: str = ""
    insertions: int = 0
    deletions: int = 0
    is_merge: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "sha": self.sha, "short_sha": self.short_sha,
            "author_name": self.author_name, "author_email": self.author_email,
            "timestamp": self.timestamp.isoformat(), "message": self.message,
            "files_changed": self.files_changed, "insertions": self.insertions,
            "deletions": self.deletions, "is_merge": self.is_merge,
        }

    @property
    def sha(self) -> str:
        return self.commit_hash

@dataclass
class HotspotScore:
    file_path: str
    churn_score: float
    complexity_score: float
    combined_score: float
