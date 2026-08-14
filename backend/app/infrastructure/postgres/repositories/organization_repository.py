from uuid import UUID
from sqlalchemy import select, delete, update
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
from app.infrastructure.postgres.repositories.base_repository import BaseRepository
from app.domain.models import Organization, Membership, User
from app.domain.enums import MemberRole

class OrganizationRepository(BaseRepository[Organization]):
    def __init__(self, session: AsyncSession):
        super().__init__(session, Organization)
    
    async def get_by_slug(self, slug: str) -> Organization | None:
        result = await self.session.execute(
            select(Organization).where(Organization.slug == slug)
        )
        return result.scalar_one_or_none()
    
    async def list_by_user(self, user_id: UUID) -> list[Organization]:
        result = await self.session.execute(
            select(Organization)
            .join(Membership)
            .where(Membership.user_id == user_id)
        )
        return list(result.scalars().all())
    
    async def get_user_role(self, org_id: UUID, user_id: UUID) -> MemberRole | None:
        result = await self.session.execute(
            select(Membership.role)
            .where(Membership.organization_id == org_id)
            .where(Membership.user_id == user_id)
        )
        return result.scalar_one_or_none()
    
    async def add_member(self, org_id: UUID, user_id: UUID, role: MemberRole) -> Membership:
        membership = Membership(organization_id=org_id, user_id=user_id, role=role)
        self.session.add(membership)
        await self.session.flush()
        await self.session.refresh(membership)
        return membership
    
    async def update_member_role(self, org_id: UUID, user_id: UUID, role: MemberRole) -> None:
        await self.session.execute(
            update(Membership)
            .where(Membership.organization_id == org_id)
            .where(Membership.user_id == user_id)
            .values(role=role)
        )
    
    async def remove_member(self, org_id: UUID, user_id: UUID) -> None:
        await self.session.execute(
            delete(Membership)
            .where(Membership.organization_id == org_id)
            .where(Membership.user_id == user_id)
        )
    
    async def list_members(self, org_id: UUID) -> list[tuple[User, Membership]]:
        result = await self.session.execute(
            select(User, Membership)
            .join(Membership, User.id == Membership.user_id)
            .where(Membership.organization_id == org_id)
        )
        return [(row.User, row.Membership) for row in result.all()]
