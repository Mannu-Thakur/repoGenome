import structlog
from typing import Dict, Any
from app.workers.pipelines.state_machine import JobStateMachine
from app.workers.pipelines.stages.base_stage import PipelineContext

# Import necessary incremental stages
from app.workers.pipelines.stages.normalize import NormalizeStage
from app.workers.pipelines.stages.parse import ParseStage
from app.workers.pipelines.stages.graph_build import GraphBuildStage
from app.workers.pipelines.stages.risk_analysis import RiskAnalysisStage
from app.workers.pipelines.stages.embedding import EmbeddingStage

logger = structlog.get_logger(__name__)

class IncrementalPipeline:
    def __init__(self):
        self.state_machine = JobStateMachine()
        self.stages = [
            NormalizeStage(), # Identify changed files
            ParseStage(), # Re-parse only changed files
            GraphBuildStage(), # Update affected nodes in Neo4j
            RiskAnalysisStage(), # Re-evaluate risk
            EmbeddingStage() # Re-embed changed chunks
        ]

    async def execute(self, payload: Dict[str, Any]) -> None:
        # In reality we'd get a proper job_id
        job_id = payload.get("id", "incremental_job")
        logger.bind(job_id=job_id).info("Starting IncrementalPipeline")
        
        await self.state_machine.transition(job_id, "IN_PROGRESS", progress=0, message="Incremental pipeline started")
        
        context = PipelineContext(job_id=job_id, data={"webhook_payload": payload})
        total_stages = len(self.stages)
        
        for i, stage in enumerate(self.stages):
            progress = int(((i + 1) / total_stages) * 100)
            await self.state_machine.transition(job_id, "IN_PROGRESS", progress=progress, message=f"Executing {stage.name}")
            
            result = await stage.execute(context)
            if not result.success:
                logger.bind(job_id=job_id, stage=stage.name).error(f"Stage failed: {result.message}", exc_info=result.error)
                await self.state_machine.transition(job_id, "FAILED", progress=progress, message=f"Stage {stage.name} failed: {result.message}")
                return
                
        await self.state_machine.transition(job_id, "COMPLETED", progress=100, message="Incremental pipeline completed successfully")
        logger.bind(job_id=job_id).info("IncrementalPipeline completed successfully")
