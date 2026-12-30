from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import Organization, Repository


class Project(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'projects'
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(String(1000))
    
    organization: Mapped["Organization"] = relationship(back_populates='projects')
    repositories: Mapped[list["Repository"]] = relationship(back_populates='project', cascade='all, delete-orphan')
