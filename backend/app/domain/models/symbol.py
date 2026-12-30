import uuid
from sqlalchemy import String, Integer, ForeignKey, Enum as SQLEnum, Boolean, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import SymbolType, LanguageCode

class Symbol(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'symbols'
    repository_version_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('repository_versions.id', ondelete='CASCADE'), nullable=False, index=True)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('file_records.id', ondelete='CASCADE'), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    qualified_name: Mapped[str] = mapped_column(String(1024), nullable=False, index=True)
    symbol_type: Mapped[SymbolType] = mapped_column(SQLEnum(SymbolType, name='symbol_type_enum'), nullable=False)
    language: Mapped[LanguageCode] = mapped_column(SQLEnum(LanguageCode, name='language_code_enum'), nullable=False)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    start_column: Mapped[int] = mapped_column(Integer, nullable=False)
    end_column: Mapped[int] = mapped_column(Integer, nullable=False)
    visibility: Mapped[str | None] = mapped_column(String(50))
    signature: Mapped[str | None] = mapped_column(String(2048))
    complexity: Mapped[int | None] = mapped_column(Integer)
    is_test: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    metadata_: Mapped[dict[str, object] | None] = mapped_column('metadata', JSON)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)

