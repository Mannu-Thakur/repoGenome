from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import IndexJob


class IndexStage(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'index_stages'
    job_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('index_jobs.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(100), nullable=False)
    
    job: Mapped["IndexJob"] = relationship(back_populates='stages')
