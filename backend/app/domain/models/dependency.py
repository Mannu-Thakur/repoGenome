import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Dependency(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'dependencies'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    source_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False)
    target_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(100), nullable=False)
