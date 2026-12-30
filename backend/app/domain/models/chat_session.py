from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import ChatMessage


class ChatSession(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'chat_sessions'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    repository_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey('repositories.id', ondelete='CASCADE'),
        nullable=True,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(255), nullable=False)

    messages: Mapped[list["ChatMessage"]] = relationship(back_populates='session', cascade='all, delete-orphan')
