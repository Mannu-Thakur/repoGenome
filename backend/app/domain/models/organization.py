from typing import TYPE_CHECKING
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.infrastructure.postgres.base import Base, UUIDMixin, TimestampMixin

if TYPE_CHECKING:
    from app.domain.models import Membership, Project


class Organization(Base, UUIDMixin, TimestampMixin):
    __tablename__ = 'organizations'
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    
    memberships: Mapped[list["Membership"]] = relationship(back_populates='organization', cascade='all, delete-orphan')
    projects: Mapped[list["Project"]] = relationship(back_populates='organization', cascade='all, delete-orphan')
