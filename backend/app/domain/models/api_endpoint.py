import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class ApiEndpoint(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'api_endpoints'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    handler_symbol_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('symbols.id', ondelete='SET NULL'))
