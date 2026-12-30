import os
from app.infrastructure.git.clone_manager import clone_manager
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult
from app.workers.pipelines.state_machine import JobStateMachine


class FinalizationStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        if context.data.get("cleanup_workspace") and context.data.get("cloned_path"):
            cloned_path = context.data["cloned_path"]
            if os.path.exists(str(cloned_path)):
                try:
                    clone_manager.cleanup(cloned_path)
                except Exception:
                    pass

        session = context.data.get("db_session")
        if session is not None:
            await session.commit()

        files_count = len(context.data.get("files") or [])
        symbols_count = len(context.data.get("symbols") or [])
        nodes_count = int(context.data.get("nodes_created", symbols_count))
        edges_count = int(context.data.get("edges_created", 0))

        sm = JobStateMachine()
        await sm.transition(
            context.job_id,
            "COMPLETED",
            progress=100,
            message="Pipeline finalized successfully",
            version_id=context.repository_version_id,
            files_processed=files_count,
            symbols_extracted=symbols_count,
            nodes_created=nodes_count,
            edges_created=edges_count,
            db_session=session,
            repository_id=str(context.data["repository_id"]) if context.data.get("repository_id") else None,
        )
        return StageResult(
            success=True,
            message=f"Finalized ({files_count} files, {symbols_count} symbols, {edges_count} edges)",
        )
