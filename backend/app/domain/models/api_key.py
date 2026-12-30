from typing import TYPE_CHECKING
import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import User


class ApiKey(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'api_keys'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    key_hash: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    user: Mapped["User"] = relationship(back_populates='api_keys')
