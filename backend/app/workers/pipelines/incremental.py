import os
from typing import Any, Dict, Optional
import structlog
from app.infrastructure.git.clone_manager import clone_manager
from app.workers.pipelines.state_machine import JobStateMachine, stage_status
from app.workers.pipelines.stages.base_stage import PipelineContext
from app.workers.pipelines.stages.fetch import FetchStage
from app.workers.pipelines.stages.clone import CloneStage
from app.workers.pipelines.stages.normalize import NormalizeStage
from app.workers.pipelines.stages.language_detect import LanguageDetectStage
from app.workers.pipelines.stages.parse import ParseStage
from app.workers.pipelines.stages.symbol_extraction import SymbolExtractionStage
from app.workers.pipelines.stages.import_analysis import ImportAnalysisStage
from app.workers.pipelines.stages.call_analysis import CallAnalysisStage
from app.workers.pipelines.stages.api_analysis import ApiAnalysisStage
from app.workers.pipelines.stages.database_analysis import DatabaseAnalysisStage
from app.workers.pipelines.stages.event_analysis import EventAnalysisStage
from app.workers.pipelines.stages.git_analysis import GitAnalysisStage
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage
from app.workers.pipelines.stages.embedding import EmbeddingStage

logger = structlog.get_logger(__name__)


class IncrementalPipeline:
    def __init__(self) -> None:
        self.state_machine = JobStateMachine()
        self.stages = [
            FetchStage(),
            CloneStage(),
            NormalizeStage(),
            LanguageDetectStage(),
            ParseStage(),
            SymbolExtractionStage(),
            ImportAnalysisStage(),
            CallAnalysisStage(),
            ApiAnalysisStage(),
            DatabaseAnalysisStage(),
            EventAnalysisStage(),
            GitAnalysisStage(),
            GraphBuildStage(),
            RiskAnalysisStage(),
            EmbeddingStage(),
        ]

    async def _is_job_cancelled(self, db_session: Any, job_id: str) -> bool:
        if db_session is None:
            return False
        import uuid
        from sqlalchemy import select
        from app.domain.enums import JobStatus
        from app.domain.models import IndexJob

        try:
            job_uuid = uuid.UUID(str(job_id))
            status = (
                await db_session.execute(select(IndexJob.status).where(IndexJob.id == job_uuid))
            ).scalar_one_or_none()
            return bool(status == JobStatus.CANCELLED)
        except Exception:
            return False

    async def execute(
        self,
        payload: Dict[str, Any],
        workspace_path: Optional[str] = None,
        repository_id: Optional[str] = None,
        repository_version_id: Optional[str] = None,
        db_session: Any = None,
        neo4j_driver: Any = None,
        branch: Optional[str] = None,
    ) -> PipelineContext:
        job_id = str(payload.get("id", "incremental_job"))
        logger.bind(job_id=job_id).info("Starting IncrementalPipeline")
        if await self._is_job_cancelled(db_session, job_id):
            logger.bind(job_id=job_id).info("Skipping IncrementalPipeline: job already cancelled")
            return PipelineContext(
                job_id=job_id,
                workspace_path=workspace_path,
                repository_version_id=repository_version_id,
                data={"cancelled": True},
            )

        await self.state_machine.transition(
            job_id,
            "CLONING",
            progress=0,
            message="Incremental pipeline started",
            db_session=db_session,
            repository_id=repository_id,
        )

        initial_data: Dict[str, Any] = {"webhook_payload": payload}
        if repository_id:
            initial_data["repository_id"] = repository_id
        if db_session is not None:
            initial_data["db_session"] = db_session
        if neo4j_driver is not None:
            initial_data["neo4j_driver"] = neo4j_driver
        if branch:
            initial_data["branch"] = branch

        context = PipelineContext(
            job_id=job_id,
            workspace_path=workspace_path,
            repository_version_id=repository_version_id,
            data=initial_data,
        )
        total_stages = len(self.stages)

        try:
            for i, stage in enumerate(self.stages):
                if await self._is_job_cancelled(db_session, job_id):
                    context.data["cancelled"] = True
                    logger.bind(job_id=job_id, stage=stage.name).info("Stopping IncrementalPipeline: job cancelled")
                    return context
                progress = int(i * 100 / total_stages)
                await self.state_machine.transition(
                    job_id,
                    stage_status(stage.name),
                    progress=progress,
                    message=f"Executing {stage.name}",
                    db_session=db_session,
                    repository_id=repository_id,
                )

                result = await stage.execute(context)
                if not result.success:
                    if db_session is not None:
                        await db_session.rollback()
                    logger.bind(job_id=job_id, stage=stage.name).error(
                        f"Stage failed: {result.message}", exc_info=result.error
                    )
                    await self.state_machine.transition(
                        job_id,
                        "FAILED",
                        progress=progress,
                        message=f"Stage {stage.name} failed: {result.message}",
                        db_session=db_session,
                        repository_id=repository_id,
                    )
                    return context

            if db_session is not None:
                await db_session.commit()

            await self.state_machine.transition(
                job_id,
                "COMPLETED",
                progress=100,
                message="Incremental pipeline completed successfully",
                version_id=repository_version_id,
                files_processed=len(context.data.get("files") or []),
                symbols_extracted=len(context.data.get("symbols") or []),
                nodes_created=int(context.data.get("nodes_created", 0)),
                edges_created=int(context.data.get("edges_created", 0)),
                db_session=db_session,
                repository_id=repository_id,
            )
            logger.bind(job_id=job_id).info("IncrementalPipeline completed successfully")
            return context
        except Exception as exc:
            logger.bind(job_id=job_id).exception("Unhandled IncrementalPipeline exception", error=str(exc))
            await self.state_machine.transition(
                job_id,
                "FAILED",
                progress=0,
                message=f"Incremental pipeline failed: {str(exc)[:300]}",
                db_session=db_session,
                repository_id=repository_id,
            )
            raise
        finally:
            if context.data.get("cleanup_workspace") and context.data.get("cloned_path"):
                cloned_path = context.data["cloned_path"]
                if os.path.exists(str(cloned_path)):
                    try:
                        clone_manager.cleanup(cloned_path)
                        context.data["cleanup_workspace"] = False
                    except Exception as cleanup_err:
                        logger.warning("Failed to clean up incremental workspace", error=str(cleanup_err))
