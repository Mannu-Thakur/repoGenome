import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class EventChannel(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'event_channels'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
