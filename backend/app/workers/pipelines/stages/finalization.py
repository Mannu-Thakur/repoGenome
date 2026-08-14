from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult
from app.workers.pipelines.state_machine import JobStateMachine

class FinalizationStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Update job status to COMPLETED, update repository metrics, clean up workspace
        sm = JobStateMachine()
        await sm.transition(context.job_id, "COMPLETED", progress=100, message="Pipeline finalized successfully")
        return StageResult(success=True, message="Pipeline finalized successfully")
