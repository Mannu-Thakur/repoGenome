from typing import TYPE_CHECKING, Any
import uuid
from sqlalchemy import String, ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import RepositoryBranch


class RepositoryVersion(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_versions'
    repository_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('repository_branches.id', ondelete='CASCADE'), nullable=True)
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False, index=True, default='head')
    
    git_commits: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)

    branch: Mapped["RepositoryBranch | None"] = relationship(back_populates='versions')

