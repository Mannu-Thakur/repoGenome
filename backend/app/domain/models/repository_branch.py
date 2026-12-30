from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import RepositorySource, RepositoryVersion


class RepositoryBranch(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_branches'
    source_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_sources.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    
    source: Mapped["RepositorySource"] = relationship(back_populates='branches')
    versions: Mapped[list["RepositoryVersion"]] = relationship(back_populates='branch', cascade='all, delete-orphan')
