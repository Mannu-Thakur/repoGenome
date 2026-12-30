from typing import TYPE_CHECKING
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.enums import SourceType
    from app.domain.models import IndexJob, Project, RepositorySource


class Repository(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repositories'
    if TYPE_CHECKING:
        # Service-enriched fields, not mapped database columns.
        branch: str | None
        source_type: SourceType
        stats: dict[str, object]

    project_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('projects.id', ondelete='CASCADE'), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    
    project: Mapped["Project | None"] = relationship(back_populates='repositories')
    sources: Mapped[list["RepositorySource"]] = relationship(back_populates='repository', cascade='all, delete-orphan')
    index_jobs: Mapped[list["IndexJob"]] = relationship(back_populates='repository', cascade='all, delete-orphan')

