from pydantic import BaseModel, ConfigDict
from datetime import datetime
import uuid
from app.domain.enums import JobType, JobStatus, JobTrigger

class IndexJobCreate(BaseModel):
    repository_id: uuid.UUID
    job_type: JobType
    trigger: JobTrigger = JobTrigger.MANUAL
    commit_sha: str | None = None

class IndexJobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    repository_id: uuid.UUID
    job_type: JobType
    status: JobStatus
    trigger: JobTrigger
    commit_sha: str | None
    base_commit_sha: str | None
    progress: int
    current_stage: str | None
    files_total: int
    files_processed: int
    symbols_extracted: int
    graph_nodes_created: int
    graph_edges_created: int
    error_code: str | None
    error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    retry_count: int
    created_at: datetime
    updated_at: datetime

class IndexJobProgress(BaseModel):
    job_id: uuid.UUID
    status: JobStatus
    progress: int
    current_stage: str | None
