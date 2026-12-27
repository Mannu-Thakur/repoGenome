import asyncio
import os
import uuid
from pathlib import Path
from typing import List, Dict, Any, Optional
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.models import Repository, RepositorySource
from app.infrastructure.git.analyzer import GitAnalyzer

logger = structlog.get_logger(__name__)


def _is_within_workspace_root(candidate: Path) -> bool:
    try:
        root = os.path.realpath(settings.workers.workspace_root)
        target = os.path.realpath(str(candidate))
        return os.path.commonpath([root, target]) == root
    except ValueError:
        return False


class GitService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def _resolve_local_git_dir(self, repository_id: uuid.UUID) -> Optional[Path]:
        if not self.session:
            return None
        repo = (
            await self.session.execute(
                select(Repository).where(Repository.id == repository_id, Repository.deleted_at.is_(None))
            )
        ).scalars().first()
        if not repo:
            return None

        source = (
            await self.session.execute(
                select(RepositorySource)
                .where(RepositorySource.repository_id == repository_id)
                .order_by(RepositorySource.created_at.desc())
            )
        ).scalars().first()

        candidates: List[Path] = []
        if source and source.source_url and os.path.isdir(source.source_url):
            src_path = Path(source.source_url)
            if settings.app_env != "production" or _is_within_workspace_root(src_path):
                candidates.append(src_path)
        elif repo.name == "repoGenome/backend":
            candidates.append(Path(__file__).resolve().parents[4])

        for candidate in candidates:
            if (candidate / ".git").exists():
                return candidate
            if (candidate.parent / ".git").exists():
                return candidate.parent
        return None

    async def list_commits(self, repository_id: uuid.UUID, max_count: int = 30) -> List[Dict[str, Any]]:
        logger.info("Listing commits", repository_id=str(repository_id))
        git_dir = await self._resolve_local_git_dir(repository_id)
        if not git_dir:
            return []

        def _read_commits() -> List[Dict[str, Any]]:
            with GitAnalyzer(git_dir) as analyzer:
                commits = analyzer.get_commits("HEAD", max_count=min(max(max_count, 1), 200))
            return [
                {
                    "sha": c.sha,
                    "short_sha": c.short_sha,
                    "author_name": c.author_name,
                    "author_email": c.author_email,
                    "timestamp": c.timestamp.isoformat(),
                    "message": c.message,
                    "files_changed": c.files_changed,
                    "insertions": c.insertions,
                    "deletions": c.deletions,
                    "is_merge": c.is_merge,
                }
                for c in commits
            ]

        try:
            return await asyncio.to_thread(_read_commits)
        except Exception as err:
            logger.warning("Failed reading git commits", repository_id=str(repository_id), error=str(err))
            return []

    async def get_hotspots(self, repository_id: uuid.UUID, days: int = 90) -> List[Dict[str, Any]]:
        logger.info("Calculating hotspots", repository_id=str(repository_id))
        git_dir = await self._resolve_local_git_dir(repository_id)
        if not git_dir:
            return []

        def _compute() -> List[Dict[str, Any]]:
            with GitAnalyzer(git_dir) as analyzer:
                commits = analyzer.get_commits("HEAD", max_count=100)
                file_set = []
                seen = set()
                for c in commits:
                    for f in c.files_changed:
                        if f not in seen:
                            seen.add(f)
                            file_set.append(f)
                        if len(file_set) >= 50:
                            break
                    if len(file_set) >= 50:
                        break
                if not file_set:
                    return []
                churn_map = analyzer.compute_file_churn(file_set, days=days)
            hotspots = [
                {
                    "file_path": path,
                    "commit_count": churn.commit_count,
                    "author_count": churn.author_count,
                    "primary_author": churn.primary_author,
                    "primary_author_pct": round(churn.primary_author_pct, 1),
                    "bug_fix_commit_count": churn.bug_fix_commit_count,
                }
                for path, churn in churn_map.items()
                if churn.commit_count > 0
            ]
            hotspots.sort(key=lambda h: (h["commit_count"], h["bug_fix_commit_count"]), reverse=True)
            return hotspots[:25]

        try:
            return await asyncio.to_thread(_compute)
        except Exception as err:
            logger.warning("Failed calculating git hotspots", repository_id=str(repository_id), error=str(err))
            return []
