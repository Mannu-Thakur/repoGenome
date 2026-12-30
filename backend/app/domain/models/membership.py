from typing import TYPE_CHECKING
import uuid
from sqlalchemy import ForeignKey, Enum as SQLEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin
from app.domain.enums import MemberRole

if TYPE_CHECKING:
    from app.domain.models import Organization, User


class Membership(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'memberships'
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    organization_id: Mapped[uuid.UUID] = mapped_column(ForeignKey('organizations.id', ondelete='CASCADE'), nullable=False)
    role: Mapped[MemberRole] = mapped_column(SQLEnum(MemberRole, name='member_role_enum'), nullable=False)
    
    user: Mapped["User"] = relationship(back_populates='memberships')
    organization: Mapped["Organization"] = relationship(back_populates='memberships')
