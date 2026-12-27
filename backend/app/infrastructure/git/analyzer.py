import re
import git
from pathlib import Path
from datetime import datetime, timezone
from collections import defaultdict
from app.analysis.git_analysis.models import CommitData, FileChurn
from app.core.exceptions import AnalysisError

_SAFE_REV_RE = re.compile(r"^[a-zA-Z0-9._/\-~^]{1,255}$")


def _validate_rev(value: str, label: str = "revision") -> str:
    clean = (value or "").strip()
    if not clean or clean.startswith("-") or ".." in clean or not _SAFE_REV_RE.match(clean):
        raise AnalysisError(f"Invalid git {label}: {value!r}")
    return clean


class GitAnalyzer:
    def __init__(self, repo_path: Path):
        self.repo = git.Repo(str(repo_path))

    def close(self) -> None:
        self.repo.close()

    def __enter__(self) -> "GitAnalyzer":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def get_commits(self, branch: str, max_count: int = 1000) -> list[CommitData]:
        """Read real commit history from git object store."""
        safe_branch = _validate_rev(branch, "branch")
        safe_max = max(1, min(int(max_count), 10000))
        commits = []
        for commit in self.repo.iter_commits(safe_branch, max_count=safe_max):
            commits.append(CommitData(
                commit_hash=commit.hexsha,
                short_sha=commit.hexsha[:7],
                author_email=commit.author.email,
                author_name=commit.author.name,
                timestamp=datetime.fromtimestamp(commit.committed_date, tz=timezone.utc),
                message=commit.message.strip()[:500],
                files_changed=list(commit.stats.files.keys()),
                insertions=commit.stats.total['insertions'],
                deletions=commit.stats.total['deletions'],
                is_merge=len(commit.parents) > 1,
            ))
        return commits

    def compute_file_churn(self, file_paths: list[str], days: int = 90) -> dict[str, FileChurn]:
        """Compute real churn metrics per file from git log."""
        safe_days = max(1, min(int(days), 3650))
        since = f'--since={safe_days} days ago'
        churn_map = {}
        for path in file_paths:
            if not path or "\x00" in path or path.startswith("-"):
                churn_map[path] = FileChurn(file_path=path, commit_count=0, author_count=0)
                continue
            try:
                log = self.repo.git.log(since, '--follow', '--format=%H', '--', path)
                commit_shas = [s for s in log.strip().split('\n') if s]
                authors = defaultdict(int)
                bug_fixes = 0
                for sha in commit_shas:
                    try:
                        commit = self.repo.commit(sha)
                        authors[commit.author.email] += 1
                        msg = commit.message.lower()
                        if any(kw in msg for kw in ['fix', 'bug', 'hotfix', 'patch', 'error']):
                            bug_fixes += 1
                    except Exception:
                        continue
                churn_map[path] = FileChurn(
                    file_path=path,
                    commit_count=len(commit_shas),
                    author_count=len(authors),
                    primary_author=max(authors, key=authors.get) if authors else None,
                    primary_author_pct=(
                        max(authors.values()) / sum(authors.values()) * 100
                        if authors else 0.0
                    ),
                    bug_fix_commit_count=bug_fixes,
                    authors=set(authors.keys()),
                )
            except Exception:
                churn_map[path] = FileChurn(file_path=path, commit_count=0, author_count=0)
        return churn_map
    
    def get_changed_files(self, base_sha: str, head_sha: str) -> list[str]:
        """Get files changed between two commits."""
        safe_base = _validate_rev(base_sha, "base_sha")
        safe_head = _validate_rev(head_sha, "head_sha")
        try:
            diff = self.repo.git.diff('--name-only', safe_base, safe_head)
            return [f for f in diff.strip().split('\n') if f]
        except git.GitCommandError as e:
            raise AnalysisError(f'Git diff failed: {e}')
