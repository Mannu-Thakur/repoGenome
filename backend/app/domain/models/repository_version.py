import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class RepositoryVersion(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_versions'
    repository_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=True)
    branch_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('repository_branches.id', ondelete='CASCADE'), nullable=True)
    commit_sha: Mapped[str] = mapped_column(String(40), nullable=False, index=True, default='head')
    
    branch: Mapped["RepositoryBranch | None"] = relationship(back_populates='versions')

