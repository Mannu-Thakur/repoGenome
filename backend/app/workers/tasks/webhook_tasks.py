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


def _extract_branch_from_ref(ref: Any) -> str | None:
    if isinstance(ref, str) and ref.startswith("refs/heads/"):
        branch = ref[len("refs/heads/") :].strip()
        return branch or None
    return None


async def _mark_job_failed(job_id: str, error_message: str) -> None:
    from app.infrastructure.postgres.session import AsyncSessionLocal, dispose_engine
    from app.workers.pipelines.state_machine import JobStateMachine

    try:
        async with AsyncSessionLocal() as session:
            await JobStateMachine().transition(
                job_id,
                "FAILED",
                progress=0,
                message=error_message[:950],
                db_session=session,
            )
    finally:
        try:
            await dispose_engine()
        except Exception:
            pass


async def _run_webhook_incremental(
    payload: Dict[str, Any],
    job_id_out: list[str] | None = None,
) -> bool:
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
            job_id_str = str(job.id)
            if job_id_out is not None:
                job_id_out.append(job_id_str)
            version = RepositoryVersion(
                id=uuid.uuid4(),
                repository_id=src.repository_id,
                commit_sha=commit_sha,
            )
            session.add(job)
            session.add(version)
            await session.commit()

            try:
                neo4j_driver = await asyncio.wait_for(get_driver(), timeout=5.0)
            except Exception:
                neo4j_driver = None

            branch = _extract_branch_from_ref(payload.get("ref"))
            enriched_payload = {**payload, "id": job_id_str}
            pipeline = IncrementalPipeline()
            await pipeline.execute(
                enriched_payload,
                repository_id=str(src.repository_id),
                repository_version_id=str(version.id),
                db_session=session,
                neo4j_driver=neo4j_driver,
                branch=branch,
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

    created_job_ids: list[str] = []
    try:
        asyncio.run(_run_webhook_incremental(payload, job_id_out=created_job_ids))
        logger.info("process_github_webhook task completed successfully")
    except Exception as exc:
        logger.exception("process_github_webhook task failed", exc=exc)
        if getattr(self.request, "retries", 0) >= self.max_retries:
            job_id = created_job_ids[0] if created_job_ids else payload.get("id")
            if job_id:
                try:
                    asyncio.run(_mark_job_failed(str(job_id), f"Webhook incremental failed after retries: {exc}"))
                except Exception:
                    pass
            raise
        self.retry(exc=exc, countdown=10)
