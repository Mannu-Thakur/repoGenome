from typing import TYPE_CHECKING
import uuid
from sqlalchemy import String, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import ChatSession


class ChatMessage(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'chat_messages'
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('chat_sessions.id', ondelete='CASCADE'), nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)
    content: Mapped[str] = mapped_column(String, nullable=False)
    
    session: Mapped["ChatSession"] = relationship(back_populates='messages')
