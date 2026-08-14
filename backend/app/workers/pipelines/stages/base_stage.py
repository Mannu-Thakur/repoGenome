from typing import Protocol, Any, Dict, Optional
from dataclasses import dataclass
import time
import structlog

logger = structlog.get_logger(__name__)

@dataclass
class PipelineContext:
    job_id: str
    repository_version_id: Optional[str] = None
    workspace_path: Optional[str] = None
    # other context items like parsed files, DB sessions, etc.
    data: Dict[str, Any] = None

    def __post_init__(self):
        if self.data is None:
            self.data = {}

@dataclass
class StageResult:
    success: bool
    message: str = ""
    error: Optional[Exception] = None

class PipelineStage(Protocol):
    async def execute(self, context: PipelineContext) -> StageResult:
        ...

class BasePipelineStage:
    @property
    def name(self) -> str:
        return self.__class__.__name__

    async def execute(self, context: PipelineContext) -> StageResult:
        start_time = time.time()
        logger.bind(stage=self.name, job_id=context.job_id).info(f"Starting stage {self.name}")
        try:
            result = await self._execute(context)
            elapsed = time.time() - start_time
            logger.bind(stage=self.name, job_id=context.job_id, elapsed_sec=elapsed).info(f"Completed stage {self.name}")
            return result
        except Exception as e:
            elapsed = time.time() - start_time
            logger.bind(stage=self.name, job_id=context.job_id, elapsed_sec=elapsed).exception(f"Failed stage {self.name}", exc=e)
            return StageResult(success=False, error=e)

    async def _execute(self, context: PipelineContext) -> StageResult:
        raise NotImplementedError
