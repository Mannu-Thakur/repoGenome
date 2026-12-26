from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.models import AuditEvent
from app.infrastructure.postgres.repositories.audit_repository import AuditRepository

logger = structlog.get_logger(__name__)


class AuditService:
    def __init__(self, session: Optional[AsyncSession] = None):
        self.session = session

    async def get_audit_logs(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        filters = filters or {}
        logger.info("Getting audit logs", filter_keys=list(filters.keys()))
        if not self.session:
            return []

        query = select(AuditEvent)
        if filters.get("user_id"):
            uid = filters["user_id"]
            query = query.where(AuditEvent.user_id == (uid if isinstance(uid, uuid.UUID) else uuid.UUID(str(uid))))
        if filters.get("organization_id"):
            oid = filters["organization_id"]
            query = query.where(
                AuditEvent.organization_id == (oid if isinstance(oid, uuid.UUID) else uuid.UUID(str(oid)))
            )
        if filters.get("action"):
            query = query.where(AuditEvent.action == str(filters["action"]))
        if filters.get("since"):
            query = query.where(AuditEvent.created_at >= filters["since"])
        if filters.get("until"):
            query = query.where(AuditEvent.created_at <= filters["until"])

        query = query.order_by(AuditEvent.created_at.desc()).limit(min(max(int(limit), 1), 200))
        rows = list((await self.session.execute(query)).scalars().all())
        return [
            {
                "id": str(ev.id),
                "action": ev.action,
                "resource_type": ev.resource_type,
                "resource_id": ev.resource_id,
                "user_id": str(ev.user_id) if ev.user_id else None,
                "organization_id": str(ev.organization_id) if ev.organization_id else None,
                "metadata": ev.metadata_ or {},
                "result": ev.result,
                "created_at": ev.created_at.isoformat() if ev.created_at else None,
            }
            for ev in rows
        ]

    async def create_audit_log(
        self,
        event: str,
        details: Optional[Dict[str, Any]] = None,
        user_id: Optional[uuid.UUID] = None,
        organization_id: Optional[uuid.UUID] = None,
        resource_type: str = "system",
        resource_id: Optional[str] = None,
        result: str = "success",
        commit: bool = False,
    ) -> Optional[AuditEvent]:
        logger.info("Creating audit log", audit_event=event, result=result)
        if not self.session:
            return None

        repo = AuditRepository(self.session)
        audit_row = await repo.log_event(
            user_id=user_id,
            organization_id=organization_id,
            action=event,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata=details or {},
            result=result,
        )
        if commit:
            await self.session.commit()
        return audit_row
