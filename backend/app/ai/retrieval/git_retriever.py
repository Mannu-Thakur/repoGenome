import structlog
from typing import List, Dict, Any, Optional
import git

logger = structlog.get_logger(__name__)

class GitRetriever:
    def __init__(self, repo_path: Optional[str] = None) -> None:
        self.repo_path = repo_path

    async def retrieve_history(self, files: List[str]) -> List[Dict[str, Any]]:
        logger.info("Retrieving git history", files=files)
        results = []
        if not self.repo_path or not files:
            return results
        try:
            repo = git.Repo(self.repo_path)
            for file in files:
                commits = list(repo.iter_commits(paths=file, max_count=10))
                for c in commits:
                    results.append({
                        "file": file,
                        "commit_hash": c.hexsha,
                        "message": c.message,
                        "author": c.author.name,
                        "date": c.authored_datetime.isoformat()
                    })
        except Exception as e:
            logger.error("Failed to retrieve git history", error=str(e))
            
        return results
