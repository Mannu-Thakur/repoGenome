from typing import TYPE_CHECKING
import uuid
from datetime import datetime
from sqlalchemy import String, Integer, ForeignKey, Enum as SQLEnum, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import JobType, JobStatus, JobTrigger

if TYPE_CHECKING:
    from app.domain.models import IndexStage, Repository


class IndexJob(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'index_jobs'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    job_type: Mapped[JobType] = mapped_column(SQLEnum(JobType, name='job_type_enum'), nullable=False)
    status: Mapped[JobStatus] = mapped_column(SQLEnum(JobStatus, name='job_status_enum'), nullable=False)
    trigger: Mapped[JobTrigger] = mapped_column(SQLEnum(JobTrigger, name='job_trigger_enum'), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(40))
    base_commit_sha: Mapped[str | None] = mapped_column(String(40))
    progress: Mapped[int] = mapped_column(Integer, default=0)
    current_stage: Mapped[str | None] = mapped_column(String(255))
    files_total: Mapped[int] = mapped_column(Integer, default=0)
    files_processed: Mapped[int] = mapped_column(Integer, default=0)
    symbols_extracted: Mapped[int] = mapped_column(Integer, default=0)
    graph_nodes_created: Mapped[int] = mapped_column(Integer, default=0)
    graph_edges_created: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(String(1000))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    celery_task_id: Mapped[str | None] = mapped_column(String(255))
    
    repository: Mapped["Repository"] = relationship(back_populates='index_jobs')
    stages: Mapped[list["IndexStage"]] = relationship(back_populates='job', cascade='all, delete-orphan')
