from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.services.audit_service import AuditService
from app.core.dependencies import get_current_active_user, User
from app.infrastructure.postgres.repositories.organization_repository import OrganizationRepository
from app.infrastructure.postgres.session import get_db

router = APIRouter(prefix="/audit", tags=["Audit"])


@router.get("")
async def list_audit_events(
    organization_id: Optional[str] = Query(default=None),
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    filters: dict[str, str | uuid.UUID] = {}
    if organization_id:
        try:
            org_uuid = uuid.UUID(organization_id)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid organization ID")
        org_repo = OrganizationRepository(db)
        role = await org_repo.get_user_role(org_uuid, current_user.id)
        if role is None and not current_user.is_superuser:
            raise HTTPException(status_code=403, detail="Not a member of this organization")
        if current_user.is_superuser and not await org_repo.get_by_id(org_uuid):
            raise HTTPException(status_code=404, detail="Organization not found")
        filters["organization_id"] = org_uuid
    else:
        filters["user_id"] = current_user.id

    if action:
        filters["action"] = action.strip()

    service = AuditService(session=db)
    return await service.get_audit_logs(filters=filters, limit=limit)
