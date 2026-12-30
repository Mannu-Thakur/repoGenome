import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.v1.organizations import MemberUpdate, change_role, delete_project, remove_member
from app.domain.enums import MemberRole
from app.domain.models import Membership, Organization, Project, Repository, User
from app.infrastructure.postgres.base import Base
from app.schemas.repository import RepositoryCreate


@pytest.mark.parametrize("source", [None, "", "   ", "x" * 1025])
def test_invalid_source_never_indexes_a_fallback(source: str | None) -> None:
    with pytest.raises(ValidationError):
        RepositoryCreate.model_validate({"name": "repo", "source_url": source})


async def test_last_owner_and_project_lifecycle() -> None:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with async_sessionmaker(engine, expire_on_commit=False)() as db:
        org = Organization(name="Example", slug="example")
        owner = User(email="a@example.org", hashed_password="unused")
        project = Project(name="Example", organization=org)
        repo = Repository(name="repo", project=project)
        db.add_all([repo, Membership(organization=org, user=owner, role=MemberRole.OWNER)])
        await db.commit()
        oid, uid = str(org.id), str(owner.id)
        downgrade = MemberUpdate(role="member")
        with pytest.raises(HTTPException) as demotion:
            await change_role(oid, uid, downgrade, owner, db)
        assert demotion.value.status_code == 409
        with pytest.raises(HTTPException) as removal:
            await remove_member(oid, uid, owner, db)
        assert removal.value.status_code == 409
        second = User(email="b@example.org", hashed_password="unused")
        db.add(Membership(organization=org, user=second, role=MemberRole.OWNER))
        await db.commit()
        await delete_project(oid, str(project.id), owner, db)
        assert await db.get(Project, project.id) is None
        assert await db.get(Repository, repo.id) is None
        result = await change_role(oid, uid, downgrade, owner, db)
        assert result["role"] == "member"
    await engine.dispose()
