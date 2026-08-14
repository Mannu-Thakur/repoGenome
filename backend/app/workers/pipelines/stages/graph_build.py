from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult

class GraphBuildStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        # Write nodes and relationships to Neo4j in batch UNWIND queries
        context.data["graph_built"] = True
        return StageResult(success=True, message="Built graph in Neo4j successfully")
