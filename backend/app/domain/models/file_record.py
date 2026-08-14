import uuid
from sqlalchemy import String, Integer, ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import LanguageCode

class FileRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'file_records'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    language: Mapped[LanguageCode | None] = mapped_column(SQLEnum(LanguageCode, name='language_code_enum'), nullable=True)
    lines: Mapped[int] = mapped_column(Integer, default=0)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)

