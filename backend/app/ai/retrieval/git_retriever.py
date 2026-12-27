import asyncio
import os
import structlog
from typing import List, Dict, Any, Optional
import git

logger = structlog.get_logger(__name__)


def _is_safe_repo_relpath(repo_root: str, raw_path: str) -> bool:
    clean = (raw_path or "").strip()
    if not clean or "\x00" in clean or clean.startswith("-") or os.path.isabs(clean):
        return False
    normalized = clean.replace("\\", "/")
    if ".." in normalized.split("/") or (len(normalized) >= 2 and normalized[1] == ":" and normalized[0].isalpha()):
        return False
    base = os.path.realpath(repo_root)
    target = os.path.realpath(os.path.join(repo_root, clean))
    try:
        return os.path.commonpath([base, target]) == base
    except ValueError:
        return False


class GitRetriever:
    def __init__(self, repo_path: Optional[str] = None) -> None:
        self.repo_path = repo_path

    def _read_history_sync(self, files: List[str]) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        assert self.repo_path is not None
        repo = git.Repo(self.repo_path)
        try:
            for file in files:
                if not _is_safe_repo_relpath(self.repo_path, file):
                    continue
                commits = list(repo.iter_commits(paths=file, max_count=10))
                for c in commits:
                    results.append({
                        "file": file,
                        "commit_hash": c.hexsha,
                        "message": c.message,
                        "author": c.author.name,
                        "date": c.authored_datetime.isoformat(),
                    })
        finally:
            repo.close()
        return results

    async def retrieve_history(self, files: List[str]) -> List[Dict[str, Any]]:
        logger.info("Retrieving git history", files=files)
        if not self.repo_path or not files:
            return []
        try:
            return await asyncio.to_thread(self._read_history_sync, files)
        except Exception as e:
            logger.error("Failed to retrieve git history", error=str(e))
            return []
