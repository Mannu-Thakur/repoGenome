import uuid
from datetime import datetime
from sqlalchemy import String, ForeignKey, DateTime, func, Index, JSON
from sqlalchemy.orm import Mapped, mapped_column
from app.infrastructure.postgres.base import Base

class AuditEvent(Base):
    __tablename__ = 'audit_events'
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('users.id', ondelete='SET NULL'))
    organization_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey('organizations.id', ondelete='SET NULL'))
    action: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    resource_type: Mapped[str | None] = mapped_column(String(100))
    resource_id: Mapped[str | None] = mapped_column(String(255))
    metadata_: Mapped[dict | None] = mapped_column('metadata', JSON)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(String(1024))
    request_id: Mapped[str | None] = mapped_column(String(255))
    result: Mapped[str] = mapped_column(String(50), nullable=False) # 'success' or 'failure'
    
    __table_args__ = (
        Index('ix_audit_events_org_created_desc', 'organization_id', 'created_at'),
    )

