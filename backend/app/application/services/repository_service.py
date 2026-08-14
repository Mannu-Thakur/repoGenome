import os
import uuid
import asyncio
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.domain.models import Repository, RepositorySource, Symbol, FileRecord, RiskFinding, APIEndpoint, RepositoryVersion
from app.domain.enums import SourceType
from app.schemas.repository import RepositoryCreate
from app.infrastructure.git.clone_manager import clone_manager

logger = structlog.get_logger(__name__)

class RepositoryService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_repository(self, repo_in: RepositoryCreate) -> Repository:
        logger.bind(repo_name=repo_in.name)
        repo_id = uuid.uuid4()
        repo = Repository(
            id=repo_id,
            project_id=repo_in.project_id,
            name=repo_in.name
        )
        source_url_str = str(repo_in.source_url or "https://github.com/repoGenome/backend")
        source = RepositorySource(
            id=uuid.uuid4(),
            repository_id=repo_id,
            source_type=repo_in.source_type or SourceType.GITHUB,
            source_url=source_url_str
        )
        self.session.add(repo)
        self.session.add(source)
        await self.session.commit()
        await self.session.refresh(repo)

        # Fixed: offload indexing to a background task so the API returns immediately.
        # Previously this blocked the HTTP response for the entire clone+index duration.
        asyncio.create_task(self._background_index(repo_id, str(source_url_str)))

        metrics = await self.get_repository_metrics(repo_id)
        repo.stats = metrics
        logger.info("Repository created")
        return repo

    async def _background_index(self, repo_id: uuid.UUID, source_url_str: str) -> None:
        """Clone (if remote) and index the repository in the background."""
        cloned_path = None
        target_dir = None
        try:
            if source_url_str.startswith(('http://', 'https://', 'git://', 'git@')):
                try:
                    cloned_path = await clone_manager.shallow_clone(source_url_str)
                    target_dir = str(cloned_path)
                except Exception as clone_err:
                    logger.warning("Failed to clone remote repository", url=source_url_str, error=str(clone_err))

            if not target_dir:
                if os.path.exists(source_url_str) and os.path.isdir(source_url_str):
                    target_dir = source_url_str

            if target_dir and os.path.exists(target_dir):
                from app.application.services.indexer import CodebaseIndexer
                from app.infrastructure.postgres.session import AsyncSessionLocal
                async with AsyncSessionLocal() as bg_session:
                    indexer = CodebaseIndexer(bg_session)
                    await indexer.index_directory(repo_id, target_dir)
            else:
                logger.warning("Skipping background indexing: source unavailable", url=source_url_str)
        except Exception as e:
            logger.error("Background indexing failed", repo_id=str(repo_id), error=str(e))
        finally:
            if cloned_path and os.path.exists(str(cloned_path)):
                try:
                    clone_manager.cleanup(cloned_path)
                except Exception:
                    pass

    async def list_repositories(self) -> List[Repository]:
        stmt = select(Repository).where(Repository.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        repos = list(result.scalars().all())
        for r in repos:
            metrics = await self.get_repository_metrics(r.id)
            r.stats = metrics
        return repos


    async def get_repository(self, repo_id: uuid.UUID) -> Optional[Repository]:
        stmt = select(Repository).where(Repository.id == repo_id, Repository.deleted_at.is_(None))
        result = await self.session.execute(stmt)
        return result.scalars().first()

    async def soft_delete_repository(self, repo_id: uuid.UUID) -> bool:
        repo = await self.get_repository(repo_id)
        if repo:
            repo.deleted_at = datetime.now(timezone.utc)
            await self.session.commit()
            logger.info("Repository soft deleted", repo_id=str(repo_id))
            return True
        return False

    async def get_repository_metrics(self, repo_id: uuid.UUID) -> Dict[str, Any]:
        # Count symbols, files, risks, apis across the repository versions
        version_stmt = select(RepositoryVersion.id).where(RepositoryVersion.repository_id == repo_id)
        v_result = await self.session.execute(version_stmt)
        version_ids = list(v_result.scalars().all())

        if not version_ids:
            return {"repo_id": str(repo_id), "files": 0, "symbols": 0, "apis": 0, "risks": 0}

        file_count = (await self.session.execute(
            select(func.count(FileRecord.id)).where(FileRecord.repository_version_id.in_(version_ids))
        )).scalar() or 0

        symbol_count = (await self.session.execute(
            select(func.count(Symbol.id)).where(Symbol.repository_version_id.in_(version_ids))
        )).scalar() or 0

        api_count = (await self.session.execute(
            select(func.count(APIEndpoint.id)).where(APIEndpoint.repository_version_id.in_(version_ids))
        )).scalar() or 0

        risk_count = (await self.session.execute(
            select(func.count(RiskFinding.id)).where(RiskFinding.repository_version_id.in_(version_ids))
        )).scalar() or 0

        return {
            "repo_id": str(repo_id),
            "files": file_count,
            "symbols": symbol_count,
            "apis": api_count,
            "risks": risk_count
        }
