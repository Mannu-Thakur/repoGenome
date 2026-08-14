import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Webhook(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'webhooks'
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False)
    url: Mapped[str] = mapped_column(String(1024), nullable=False)
    secret: Mapped[str | None] = mapped_column(String(255))
