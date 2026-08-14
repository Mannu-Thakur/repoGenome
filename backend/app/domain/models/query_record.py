import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

class QueryRecord(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'query_records'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    query_text: Mapped[str] = mapped_column(String, nullable=False)
