import asyncio
import uuid
import structlog
from typing import Any, Dict
from sqlalchemy import select
from app.workers.worker import celery_app
from app.workers.pipelines.incremental import IncrementalPipeline

logger = structlog.get_logger(__name__)


def _extract_candidate_urls(payload: Dict[str, Any]) -> set[str]:
    repo_meta = payload.get("repository") or {}
    if not isinstance(repo_meta, dict):
        return set()
    urls: set[str] = set()
    for key in ("clone_url", "html_url", "git_url", "ssh_url"):
        val = repo_meta.get(key)
        if isinstance(val, str) and val.strip():
            clean = val.strip().rstrip("/")
            urls.add(clean)
            if clean.endswith(".git"):
                urls.add(clean[:-4])
            else:
                urls.add(f"{clean}.git")
    return urls


async def _run_webhook_incremental(payload: Dict[str, Any]) -> bool:
    from app.domain.enums import JobStatus, JobTrigger, JobType
    from app.domain.models import IndexJob, Repository, RepositorySource, RepositoryVersion
    from app.infrastructure.neo4j.driver import close_driver, get_driver
    from app.infrastructure.postgres.session import AsyncSessionLocal, dispose_engine

    candidate_urls = _extract_candidate_urls(payload)
    if not candidate_urls:
        logger.info("Webhook payload has no repository URLs; skipping incremental run")
        return False

    neo4j_driver = None
    try:
        async with AsyncSessionLocal() as session:
            src = (
                await session.execute(
                    select(RepositorySource)
                    .join(Repository, RepositorySource.repository_id == Repository.id)
                    .where(
                        Repository.deleted_at.is_(None),
                        RepositorySource.source_url.in_(list(candidate_urls)),
                    )
                    .order_by(RepositorySource.created_at.desc())
                )
            ).scalars().first()
            if src is None:
                logger.info("No registered repository matched webhook URLs", urls=sorted(candidate_urls))
                return False

            commit_sha = str(payload.get("after") or "head")[:40]
            base_sha = payload.get("before")
            job = IndexJob(
                id=uuid.uuid4(),
                repository_id=src.repository_id,
                job_type=JobType.INCREMENTAL,
                status=JobStatus.QUEUED,
                trigger=JobTrigger.WEBHOOK,
                commit_sha=commit_sha,
                base_commit_sha=str(base_sha)[:40] if base_sha else None,
            )
            version = RepositoryVersion(
                id=uuid.uuid4(),
                repository_id=src.repository_id,
                commit_sha=commit_sha,
            )
            session.add(job)
            session.add(version)
            await session.commit()

            try:
                neo4j_driver = await get_driver()
            except Exception:
                neo4j_driver = None

            enriched_payload = {**payload, "id": str(job.id)}
            pipeline = IncrementalPipeline()
            await pipeline.execute(
                enriched_payload,
                repository_id=str(src.repository_id),
                repository_version_id=str(version.id),
                db_session=session,
                neo4j_driver=neo4j_driver,
            )
            return True
    finally:
        if neo4j_driver is not None:
            try:
                await close_driver()
            except Exception:
                pass
        try:
            await dispose_engine()
        except Exception:
            pass


@celery_app.task(bind=True, max_retries=3)
def process_github_webhook(self: Any, event_type: str, payload: Dict[str, Any]) -> None:
    logger.bind(event_type=event_type).info("Starting process_github_webhook task")
    if event_type != "push":
        logger.info("Skipping non-push webhook event")
        return

    try:
        asyncio.run(_run_webhook_incremental(payload))
        logger.info("process_github_webhook task completed successfully")
    except Exception as exc:
        logger.exception("process_github_webhook task failed", exc=exc)
        self.retry(exc=exc, countdown=10)
