from uuid import UUID
from datetime import datetime
from typing import Any
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import AuditEvent

class AuditRepository(BaseRepository[AuditEvent]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, AuditEvent)
    
    async def log_event(
        self,
        user_id: UUID | None,
        organization_id: UUID | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
        request_id: str | None = None,
        result: str = "success"
    ) -> AuditEvent:
        return await super().create(
            user_id=user_id,
            organization_id=organization_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_=metadata or {},
            ip_address=ip_address,
            user_agent=user_agent,
            request_id=request_id,
            result=result
        )
    
    async def list_by_organization(
        self, org_id: UUID, since: datetime, until: datetime, limit: int
    ) -> list[AuditEvent]:
        query = (
            select(AuditEvent)
            .where(AuditEvent.organization_id == org_id)
            .where(AuditEvent.created_at >= since)
            .where(AuditEvent.created_at <= until)
            .order_by(AuditEvent.created_at.desc())
            .limit(limit)
        )
        result = await self.session.execute(query)
        return list(result.scalars().all())
