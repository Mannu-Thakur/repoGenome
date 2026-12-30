from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import SourceType

if TYPE_CHECKING:
    from app.domain.models import Repository, RepositoryBranch


class RepositorySource(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'repository_sources'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    source_type: Mapped[SourceType] = mapped_column(SQLEnum(SourceType, name='source_type_enum'), nullable=False)
    source_url: Mapped[str] = mapped_column(String(1024), nullable=False)
    
    repository: Mapped["Repository"] = relationship(back_populates='sources')
    branches: Mapped[list["RepositoryBranch"]] = relationship(back_populates='source', cascade='all, delete-orphan')
