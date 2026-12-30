import asyncio
import os
import uuid
from pathlib import Path
from app.analysis.git_analysis.models import CommitData, FileChurn
from app.infrastructure.git.analyzer import GitAnalyzer
from app.workers.pipelines.stages.base_stage import BasePipelineStage, PipelineContext, StageResult


def _read_git_history(git_dir: Path, files: list[str]) -> tuple[list[CommitData], dict[str, FileChurn]]:
    with GitAnalyzer(git_dir) as analyzer:
        commits = analyzer.get_commits("HEAD", max_count=100)
        churn_map = analyzer.summarize_churn(days=90) if files else {}
    return commits, churn_map


class GitAnalysisStage(BasePipelineStage):
    async def _execute(self, context: PipelineContext) -> StageResult:
        workspace = context.workspace_path
        if not workspace or not os.path.isdir(workspace):
            context.data["git_history"] = []
            context.data["git_churn"] = {}
            return StageResult(success=True, message="No workspace for git analysis")

        git_dir = Path(workspace)
        if not (git_dir / ".git").exists():
            if (git_dir.parent / ".git").exists():
                git_dir = git_dir.parent
            else:
                context.data["git_history"] = []
                context.data["git_churn"] = {}
                return StageResult(success=True, message="Workspace is not a git repository; skipped history")

        try:
            files = context.data.get("files") or []
            commits, churn_map = await asyncio.to_thread(_read_git_history, git_dir, files)
            context.data["git_history"] = commits
            context.data["git_churn"] = churn_map
            session = context.data.get("db_session")
            if session is not None and context.repository_version_id:
                from app.domain.models import RepositoryVersion

                snapshot = await session.get(
                    RepositoryVersion, uuid.UUID(str(context.repository_version_id))
                )
                if snapshot is not None:
                    snapshot.git_commits = [commit.to_dict() for commit in commits]
                    await session.flush()
            return StageResult(success=True, message=f"Analyzed {len(commits)} commits and {len(churn_map)} files")
        except Exception as err:
            context.data["git_history"] = []
            context.data["git_churn"] = {}
            return StageResult(success=True, message=f"Skipped git history: {err}")
