import asyncio
import io
import uuid
import zipfile
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.websockets import WebSocketDisconnect

from app.api.v1.ws import ConnectionManager
from app.core.config import settings
from app.core.security import create_access_token
from app.domain.enums import MemberRole
from app.domain.models import Membership, Organization, Project, Repository, User
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app


def _make_zip_bytes() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("main.py", "def run():\n    return 1\n")
    return buf.getvalue()


def test_projects_crud_upload_scoping_and_websocket_rbac(
    tmp_path, monkeypatch: pytest.MonkeyPatch
):
    db_file = tmp_path / "phase11.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    owner_a, member_a, viewer_a, inactive_a, user_b = (
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
        uuid.uuid4(),
    )

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add_all([
                Organization(id=org_a, name="Org A", slug="org-a"),
                Organization(id=org_b, name="Org B", slug="org-b"),
                User(id=owner_a, email="oa@t.dev", full_name="OA", hashed_password="h", is_active=True),
                User(id=member_a, email="ma@t.dev", full_name="MA", hashed_password="h", is_active=True),
                User(id=viewer_a, email="va@t.dev", full_name="VA", hashed_password="h", is_active=True),
                User(id=inactive_a, email="ia@t.dev", full_name="IA", hashed_password="h", is_active=False),
                User(id=user_b, email="ub@t.dev", full_name="UB", hashed_password="h", is_active=True),
                Membership(organization_id=org_a, user_id=owner_a, role=MemberRole.OWNER),
                Membership(organization_id=org_a, user_id=member_a, role=MemberRole.MEMBER),
                Membership(organization_id=org_a, user_id=viewer_a, role=MemberRole.VIEWER),
                Membership(organization_id=org_a, user_id=inactive_a, role=MemberRole.MEMBER),
                Membership(organization_id=org_b, user_id=user_b, role=MemberRole.OWNER),
            ])
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)

    tok_owner = create_access_token(str(owner_a))
    tok_member = create_access_token(str(member_a))
    tok_viewer = create_access_token(str(viewer_a))
    tok_inactive = create_access_token(str(inactive_a))
    tok_b = create_access_token(str(user_b))

    hdr_owner = {"Authorization": f"Bearer {tok_owner}"}
    hdr_member = {"Authorization": f"Bearer {tok_member}"}
    hdr_viewer = {"Authorization": f"Bearer {tok_viewer}"}
    hdr_b = {"Authorization": f"Bearer {tok_b}"}

    try:
        # Projects RBAC
        assert client.post(f"/api/v1/organizations/{org_a}/projects", json={"name": "Nope"}, headers=hdr_viewer).status_code == 403
        assert client.post(f"/api/v1/organizations/{org_a}/projects", json={"name": "Nope"}, headers=hdr_b).status_code == 403

        created = client.post(
            f"/api/v1/organizations/{org_a}/projects",
            json={"name": "Core Platform", "description": "Shared backend"},
            headers=hdr_member,
        )
        assert created.status_code == 201
        proj_id = created.json()["id"]

        listed = client.get(f"/api/v1/organizations/{org_a}/projects", headers=hdr_viewer)
        assert listed.status_code == 200
        assert [p["id"] for p in listed.json()] == [proj_id]
        assert client.get(f"/api/v1/organizations/{org_a}/projects", headers=hdr_b).status_code == 403

        # ZIP upload scoping respects project_id RBAC
        zip_payload = _make_zip_bytes()
        assert client.post(
            "/api/v1/repositories/upload",
            files={"file": ("sample.zip", zip_payload, "application/zip")},
            data={"name": "b-hijack", "project_id": proj_id},
            headers=hdr_b,
        ).status_code == 403

        # Seed a repository directly in proj_id for deterministic WebSocket RBAC checks
        repo_a = uuid.uuid4()

        async def _seed_repo():
            async with session_factory() as session:
                session.add(Repository(id=repo_a, project_id=uuid.UUID(proj_id), name="ws-private"))
                await session.commit()

        asyncio.run(_seed_repo())

        # Signing out must not expose a project via the development guest workspace.
        guest_list = client.get("/api/v1/repositories")
        assert guest_list.status_code == 200
        assert str(repo_a) not in {r["id"] for r in guest_list.json()}
        assert client.get(f"/api/v1/repositories/{repo_a}").status_code == 401
        with pytest.raises(WebSocketDisconnect) as guest:
            with client.websocket_connect(f"/api/v1/ws/repositories/{repo_a}"):
                pass
        assert guest.value.code == 4003

        # WebSocket tenant checks
        with pytest.raises(WebSocketDisconnect) as exc_deact:
            with client.websocket_connect(f"/api/v1/ws/repositories/{repo_a}?token={tok_inactive}"):
                pass
        assert exc_deact.value.code == 4001

        with pytest.raises(WebSocketDisconnect) as exc_forbid:
            with client.websocket_connect(f"/api/v1/ws/repositories/{repo_a}?token={tok_b}"):
                pass
        assert exc_forbid.value.code == 4003

        with pytest.raises(WebSocketDisconnect) as exc_missing:
            with client.websocket_connect(f"/api/v1/ws/repositories/{uuid.uuid4()}?token={tok_member}"):
                pass
        assert exc_missing.value.code == 4004

        with client.websocket_connect(f"/api/v1/ws/repositories/{repo_a}?token={tok_viewer}") as ws:
            msg = ws.receive_json()
            assert msg == {"type": "repo_ws_connected", "repository_id": str(repo_a)}

        # Delete project RBAC
        assert client.delete(f"/api/v1/organizations/{org_a}/projects/{proj_id}", headers=hdr_member).status_code == 403
        assert client.delete(f"/api/v1/organizations/{org_a}/projects/{proj_id}", headers=hdr_owner).status_code == 200
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_connection_manager_filters_private_org_events_on_live_stream():
    async def _run():
        mgr = ConnectionManager()
        ws_org_a = AsyncMock()
        ws_org_b = AsyncMock()
        ws_admin = AsyncMock()

        await mgr.connect_live(ws_org_a, allowed_org_ids={"org-a"})
        await mgr.connect_live(ws_org_b, allowed_org_ids={"org-b"})
        await mgr.connect_live(ws_admin, allowed_org_ids=None)

        private_evt = {"event_id": "e-priv", "type": "job_progress", "organization_id": "org-a"}
        await mgr.broadcast_repo("repo-a", private_evt, organization_id="org-a")

        ws_org_a.send_json.assert_awaited_once_with(private_evt)
        ws_org_b.send_json.assert_not_awaited()
        ws_admin.send_json.assert_awaited_once_with(private_evt)

        public_evt = {"event_id": "e-pub", "type": "job_progress"}
        await mgr.broadcast_live(public_evt)
        assert ws_org_a.send_json.await_count == 2
        assert ws_org_b.send_json.await_count == 1
        assert ws_admin.send_json.await_count == 2

    asyncio.run(_run())
