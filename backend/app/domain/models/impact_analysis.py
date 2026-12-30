import uuid
from sqlalchemy import ForeignKey, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ImpactAnalysis(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'impact_analyses'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    results: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False)

