from app.analysis.database_analysis.detector import DatabaseDetector
from app.analysis.database_analysis.extractors.sqlalchemy import SQLAlchemyExtractor
from app.analysis.database_analysis.extractors.raw_sql import RawSQLExtractor
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


class DatabaseAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        file_sources: dict[str, str] = context.data.get("file_sources") or {}
        workspace = context.workspace_path

        db_frameworks: list[str] = []
        if workspace:
            db_frameworks = await DatabaseDetector().detect_database_frameworks(workspace)

        sa_ext = SQLAlchemyExtractor()
        sql_ext = RawSQLExtractor()
        entities = []
        queries = []

        for rel_path, source_code in file_sources.items():
            if rel_path.endswith(".py"):
                entities.extend(sa_ext.extract_models_from_source(source_code, rel_path))
            if rel_path.endswith((".py", ".sql", ".ts", ".js", ".java", ".go")):
                queries.extend(await sql_ext.extract_raw_sql(source_code, rel_path))

        context.data["db_frameworks"] = db_frameworks
        context.data["database"] = entities
        context.data["sql_queries"] = queries
        return StageResult(
            success=True,
            message=f"Detected {len(entities)} DB entities and {len(queries)} SQL queries",
        )
