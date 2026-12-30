import re
import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_active_user, User
from app.domain.enums import MemberRole
from app.domain.models import Membership, Organization, Project
from app.infrastructure.postgres.repositories.organization_repository import OrganizationRepository
from app.infrastructure.postgres.repositories.user_repository import UserRepository
from app.infrastructure.postgres.session import get_db

router = APIRouter()


class OrgCreate(BaseModel):
    name: str = Field(max_length=255)
    slug: str | None = Field(default=None, max_length=255)


class OrgUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)


class MemberInvite(BaseModel):
    email: str
    role: str = MemberRole.MEMBER.value


class MemberUpdate(BaseModel):
    role: str


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1000)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    return slug or f"org-{uuid.uuid4().hex[:8]}"


def _parse_uuid(value: str, label: str = "ID") -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except ValueError:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid {label}")


def _parse_role(role_str: str) -> MemberRole:
    try:
        return MemberRole(role_str.strip().lower())
    except ValueError:
        valid = ", ".join(r.value for r in MemberRole)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid role '{role_str}'. Expected one of: {valid}",
        )


def _serialize_org(org: Organization, role: MemberRole | None = None) -> dict[str, object]:
    payload: dict[str, object] = {
        "id": str(org.id),
        "name": org.name,
        "slug": org.slug,
        "created_at": org.created_at.isoformat() if org.created_at else None,
        "updated_at": org.updated_at.isoformat() if org.updated_at else None,
    }
    if role is not None:
        payload["role"] = role.value
    return payload


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_org(
    org_in: OrgCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    name = org_in.name.strip()
    if not name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Organization name is required")

    org_repo = OrganizationRepository(db)
    base_slug = _slugify(org_in.slug or name)
    slug = base_slug
    if await org_repo.get_by_slug(slug):
        if org_in.slug:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Organization slug already exists")
        slug = f"{base_slug[:248]}-{uuid.uuid4().hex[:6]}"

    org = await org_repo.create(name=name, slug=slug)
    await org_repo.add_member(org.id, current_user.id, MemberRole.OWNER)
    await db.commit()
    await db.refresh(org)
    return _serialize_org(org, role=MemberRole.OWNER)


@router.get("")
async def list_orgs(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    org_repo = OrganizationRepository(db)
    orgs = await org_repo.list_by_user(current_user.id)
    results = []
    for org in orgs:
        role = await org_repo.get_user_role(org.id, current_user.id)
        results.append(_serialize_org(org, role=role))
    return results


@router.get("/{org_id}")
async def get_org(
    org_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    org = await org_repo.get_by_id(org_uuid)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    role = await org_repo.get_user_role(org_uuid, current_user.id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization")
    members = await org_repo.list_members(org_uuid)
    data = _serialize_org(org, role=role)
    data["member_count"] = len(members)
    return data


@router.patch("/{org_id}")
async def update_org(
    org_id: str,
    org_in: OrgUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    org = await org_repo.get_by_id(org_uuid)
    if not org:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    role = await org_repo.get_user_role(org_uuid, current_user.id)
    if role not in {MemberRole.OWNER, MemberRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")

    if org_in.name is not None:
        trimmed = org_in.name.strip()
        if not trimmed:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Organization name cannot be empty")
        org.name = trimmed
        db.add(org)
        await db.commit()
        await db.refresh(org)

    return _serialize_org(org, role=role)


@router.get("/{org_id}/members")
async def list_members(
    org_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    role = await org_repo.get_user_role(org_uuid, current_user.id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization")

    members = await org_repo.list_members(org_uuid)
    return [
        {
            "user_id": str(user.id),
            "email": user.email,
            "full_name": user.full_name,
            "role": membership.role.value,
            "joined_at": membership.created_at.isoformat() if membership.created_at else None,
        }
        for user, membership in members
    ]


@router.post("/{org_id}/members", status_code=status.HTTP_201_CREATED)
async def invite_member(
    org_id: str,
    member_in: MemberInvite,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    actor_role = await org_repo.get_user_role(org_uuid, current_user.id)
    if actor_role not in {MemberRole.OWNER, MemberRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")

    target_role = _parse_role(member_in.role)
    if target_role == MemberRole.OWNER and actor_role != MemberRole.OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners can assign the owner role")

    user_repo = UserRepository(db)
    user = await user_repo.get_by_email(member_in.email.strip().lower())
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with this email was not found")

    existing_role = await org_repo.get_user_role(org_uuid, user.id)
    if existing_role is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User is already a member of this organization")

    await org_repo.add_member(org_uuid, user.id, target_role)
    await db.commit()
    return {
        "user_id": str(user.id),
        "email": user.email,
        "full_name": user.full_name,
        "role": target_role.value,
        "message": f"Added {user.email} as {target_role.value}",
    }


async def _require_another_owner(db: AsyncSession, org_id: uuid.UUID, target: uuid.UUID) -> None:
    other = await db.scalar(
        select(Membership.user_id).where(
            Membership.organization_id == org_id,
            Membership.role == MemberRole.OWNER,
            Membership.user_id != target,
        ).limit(1)
    )
    if other is None:
        raise HTTPException(status_code=409, detail="An organization must keep at least one owner")


@router.patch("/{org_id}/members/{user_id}")
async def change_role(
    org_id: str,
    user_id: str,
    update_in: MemberUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    target_uuid = _parse_uuid(user_id, "user ID")
    # Serialize removals and demotions before reading roles on PostgreSQL.
    await db.scalar(select(Organization.id).where(Organization.id == org_uuid).with_for_update())
    org_repo = OrganizationRepository(db)

    actor_role = await org_repo.get_user_role(org_uuid, current_user.id)
    if actor_role not in {MemberRole.OWNER, MemberRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")

    existing_role = await org_repo.get_user_role(org_uuid, target_uuid)
    if existing_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found in organization")

    new_role = _parse_role(update_in.role)
    if (new_role == MemberRole.OWNER or existing_role == MemberRole.OWNER) and actor_role != MemberRole.OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners can modify owner membership")

    if existing_role == MemberRole.OWNER and new_role != MemberRole.OWNER:
        await _require_another_owner(db, org_uuid, target_uuid)
    await org_repo.update_member_role(org_uuid, target_uuid, new_role)
    await db.commit()
    return {"user_id": str(target_uuid), "role": new_role.value, "message": f"Role updated to {new_role.value}"}


@router.delete("/{org_id}/members/{user_id}")
async def remove_member(
    org_id: str,
    user_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    target_uuid = _parse_uuid(user_id, "user ID")
    # Serialize removals and demotions before reading roles on PostgreSQL.
    await db.scalar(select(Organization.id).where(Organization.id == org_uuid).with_for_update())
    org_repo = OrganizationRepository(db)

    actor_role = await org_repo.get_user_role(org_uuid, current_user.id)
    if actor_role is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization")

    if target_uuid != current_user.id and actor_role not in {MemberRole.OWNER, MemberRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")

    existing_role = await org_repo.get_user_role(org_uuid, target_uuid)
    if existing_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Member not found in organization")

    if existing_role == MemberRole.OWNER and actor_role != MemberRole.OWNER:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only owners can remove an owner")

    if existing_role == MemberRole.OWNER:
        await _require_another_owner(db, org_uuid, target_uuid)

    await org_repo.remove_member(org_uuid, target_uuid)
    await db.commit()
    return {"message": "Member removed"}


def _serialize_project(project: Project) -> dict[str, object]:
    return {
        "id": str(project.id),
        "organization_id": str(project.organization_id),
        "name": project.name,
        "description": project.description,
        "created_at": project.created_at.isoformat() if project.created_at else None,
        "updated_at": project.updated_at.isoformat() if project.updated_at else None,
    }


@router.post("/{org_id}/projects", status_code=status.HTTP_201_CREATED)
async def create_project(
    org_id: str,
    project_in: ProjectCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, object]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    actor_role = await org_repo.get_user_role(org_uuid, current_user.id)
    if actor_role is None and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization")
    if current_user.is_superuser and not await org_repo.get_by_id(org_uuid):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")
    if actor_role not in {MemberRole.OWNER, MemberRole.ADMIN, MemberRole.MEMBER} and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Member role or higher required")

    clean_name = project_in.name.strip()
    if not clean_name:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Project name is required")

    project = Project(
        id=uuid.uuid4(),
        organization_id=org_uuid,
        name=clean_name,
        description=project_in.description.strip() if project_in.description else None,
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return _serialize_project(project)


@router.get("/{org_id}/projects")
async def list_projects(
    org_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> list[dict[str, object]]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    org_repo = OrganizationRepository(db)
    role = await org_repo.get_user_role(org_uuid, current_user.id)
    if role is None and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a member of this organization")
    if current_user.is_superuser and not await org_repo.get_by_id(org_uuid):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Organization not found")

    rows = (
        await db.execute(
            select(Project).where(Project.organization_id == org_uuid).order_by(Project.created_at.desc())
        )
    ).scalars().all()
    return [_serialize_project(p) for p in rows]


@router.delete("/{org_id}/projects/{project_id}")
async def delete_project(
    org_id: str,
    project_id: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    org_uuid = _parse_uuid(org_id, "organization ID")
    proj_uuid = _parse_uuid(project_id, "project ID")
    org_repo = OrganizationRepository(db)
    actor_role = await org_repo.get_user_role(org_uuid, current_user.id)
    if actor_role not in {MemberRole.OWNER, MemberRole.ADMIN} and not current_user.is_superuser:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner or admin role required")

    project = (
        await db.execute(
            select(Project).where(Project.id == proj_uuid, Project.organization_id == org_uuid)
        )
    ).scalars().first()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    await db.delete(project)
    await db.commit()
    return {"message": "Project deleted"}
