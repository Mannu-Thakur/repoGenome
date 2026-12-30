from typing import TYPE_CHECKING
from datetime import datetime
from sqlalchemy import String, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import ApiKey, Membership


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'users'
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_superuser: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    github_id: Mapped[str | None] = mapped_column(String(100), unique=True, index=True)
    github_username: Mapped[str | None] = mapped_column(String(100))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    
    memberships: Mapped[list["Membership"]] = relationship(back_populates='user', cascade='all, delete-orphan')
    api_keys: Mapped[list["ApiKey"]] = relationship(back_populates='user', cascade='all, delete-orphan')
