import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class Dependency(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'dependencies'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False, index=True)
    source_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False, index=True)
    target_symbol_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('symbols.id', ondelete='CASCADE'), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(100), nullable=False)
