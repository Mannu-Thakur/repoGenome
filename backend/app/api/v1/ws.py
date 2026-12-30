import asyncio
from collections import defaultdict, deque
from collections.abc import Mapping
import uuid
from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
import structlog

from app.core.config import settings
from app.core.dependencies import User, ensure_repository_access, get_accessible_org_ids
from app.core.exceptions import AuthenticationError, AuthorizationError, NotFoundError
from app.core.security import verify_token
from app.infrastructure.postgres.repositories.user_repository import UserRepository
from app.infrastructure.postgres.session import get_db

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSockets"])


class ConnectionManager:
    """Tracks live WebSocket connections for in-process real-time fan-out."""

    def __init__(self) -> None:
        self._live: set[WebSocket] = set()
        # None = unrestricted (superuser); set[str] = allowed organization IDs
        self._live_scopes: dict[WebSocket, set[str] | None] = {}
        self._repos: dict[str, set[WebSocket]] = defaultdict(set)
        self._local_events: deque[str] = deque(maxlen=512)
        self._local_event_set: set[str] = set()

    def _record_local_event(self, event_id: str | None) -> None:
        if not event_id or event_id in self._local_event_set:
            return
        if len(self._local_events) >= (self._local_events.maxlen or 512):
            oldest = self._local_events.popleft()
            self._local_event_set.discard(oldest)
        self._local_events.append(event_id)
        self._local_event_set.add(event_id)

    def is_local_event(self, event_id: str | None) -> bool:
        """Return True if this event_id was already broadcast in-process."""
        return bool(event_id and event_id in self._local_event_set)

    async def connect_live(
        self,
        websocket: WebSocket,
        allowed_org_ids: set[str] | None = None,
    ) -> None:
        await websocket.accept()
        self._live.add(websocket)
        self._live_scopes[websocket] = allowed_org_ids

    def disconnect_live(self, websocket: WebSocket) -> None:
        self._live.discard(websocket)
        self._live_scopes.pop(websocket, None)

    async def connect_repo(self, repository_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._repos[repository_id].add(websocket)

    def disconnect_repo(self, repository_id: str, websocket: WebSocket) -> None:
        conns = self._repos.get(repository_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._repos.pop(repository_id, None)

    async def broadcast_live(
        self,
        payload: Mapping[str, object],
        organization_id: str | None = None,
    ) -> None:
        event_id = payload.get("event_id")
        if isinstance(event_id, str):
            self._record_local_event(event_id)
        target_org = organization_id or payload.get("organization_id")
        stale: list[WebSocket] = []
        for ws in list(self._live):
            scope = self._live_scopes.get(ws)
            if target_org and scope is not None and str(target_org) not in scope:
                continue
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect_live(ws)

    async def broadcast_repo(
        self,
        repository_id: str,
        payload: Mapping[str, object],
        organization_id: str | None = None,
    ) -> None:
        event_id = payload.get("event_id")
        if isinstance(event_id, str):
            self._record_local_event(event_id)
        stale: list[WebSocket] = []
        for ws in list(self._repos.get(repository_id, ())):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect_repo(repository_id, ws)
        await self.broadcast_live(payload, organization_id=organization_id)


ws_manager = ConnectionManager()


async def _forward_redis_channel(websocket: WebSocket, channel: str) -> None:
    """Best-effort bridge from Redis Pub/Sub to a connected WebSocket client."""
    seen_remote: deque[str] = deque(maxlen=256)
    seen_remote_set: set[str] = set()
    try:
        from app.infrastructure.redis.pubsub import publisher

        async for event in publisher.subscribe_channel(channel, connect_timeout=0.3):
            event_id = str(event["event_id"]) if isinstance(event, dict) and event.get("event_id") else None
            if event_id:
                if ws_manager.is_local_event(event_id) or event_id in seen_remote_set:
                    continue
                if len(seen_remote) >= (seen_remote.maxlen or 256):
                    seen_remote_set.discard(seen_remote.popleft())
                seen_remote.append(event_id)
                seen_remote_set.add(event_id)
            await websocket.send_json(event)
    except asyncio.CancelledError:
        raise
    except Exception as err:
        logger.debug("Stopped Redis WebSocket bridge", channel=channel, error=str(err))


async def _authenticate_websocket(websocket: WebSocket, token: str | None) -> tuple[bool, str | None]:
    """Verify JWT access token from query param before accepting the connection.

    Staging and production require a valid access token. In development, missing
    tokens are allowed so local unauthenticated UI sessions stay connected, while
    any supplied token must be a valid access token or the socket closes with 4001.
    """
    if token is None:
        if settings.app_env != "development":
            await websocket.close(code=4001, reason="Missing authentication token")
            return False, None
        return True, None

    stripped_token = token.strip()
    if not stripped_token:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return False, None

    try:
        payload = verify_token(stripped_token)
    except AuthenticationError:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return False, None

    if payload.type != "access":
        await websocket.close(code=4001, reason="Invalid token type")
        return False, None

    return True, payload.sub


async def _resolve_ws_user(
    websocket: WebSocket,
    subject: str | None,
    db: AsyncSession,
) -> tuple[bool, User | None]:
    if subject is None:
        return True, None
    try:
        user_uuid = uuid.UUID(subject)
    except ValueError:
        if settings.app_env != "development":
            await websocket.close(code=4001, reason="Invalid token subject")
            return False, None
        return True, None

    user = await UserRepository(db).get_by_id(user_uuid)
    if user is None:
        if settings.app_env != "development":
            await websocket.close(code=4001, reason="User not found")
            return False, None
        return True, None
    if not user.is_active:
        await websocket.close(code=4001, reason="Account is deactivated")
        return False, None
    return True, user


@router.websocket("/live")
async def global_live_websocket(
    websocket: WebSocket,
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> None:
    ok, subject = await _authenticate_websocket(websocket, token)
    if not ok:
        return
    user_ok, user = await _resolve_ws_user(websocket, subject, db)
    if not user_ok:
        return

    allowed_org_ids: set[str] | None = None
    if user is None:
        allowed_org_ids = set()
    elif not user.is_superuser:
        org_ids = await get_accessible_org_ids(db, user)
        allowed_org_ids = {str(oid) for oid in org_ids}

    # Release the connection used for authorization before the long-lived receive loop.
    await db.rollback()
    await ws_manager.connect_live(websocket, allowed_org_ids=allowed_org_ids)
    logger.info("Global live WebSocket connected")
    # Only bridge global Redis repo:live stream for unrestricted/superuser sessions
    redis_task = (
        asyncio.create_task(_forward_redis_channel(websocket, "repo:live"))
        if allowed_org_ids is None
        else None
    )
    try:
        await websocket.send_json({"type": "connection_established", "status": "connected"})
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "pong", "payload": data})
    except WebSocketDisconnect:
        logger.info("Global live WebSocket disconnected")
    finally:
        if redis_task is not None:
            redis_task.cancel()
            try:
                await redis_task
            except (asyncio.CancelledError, Exception):
                pass
        ws_manager.disconnect_live(websocket)


@router.websocket("/repositories/{repository_id}")
async def repository_websocket(
    websocket: WebSocket,
    repository_id: str,
    token: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> None:
    ok, subject = await _authenticate_websocket(websocket, token)
    if not ok:
        return
    user_ok, user = await _resolve_ws_user(websocket, subject, db)
    if not user_ok:
        return

    try:
        repo_uuid = uuid.UUID(repository_id)
    except ValueError:
        # Development clients can also subscribe to named demo channels.
        if user is not None or repository_id == "live":
            await websocket.close(code=4004, reason="Repository not found")
            return
    else:
        repository_id = str(repo_uuid)
        try:
            await ensure_repository_access(db, repo_uuid, user)
        except (AuthenticationError, AuthorizationError):
            await websocket.close(code=4003, reason="Access denied to repository")
            return
        except NotFoundError:
            await websocket.close(code=4004, reason="Repository not found")
            return

    await db.rollback()
    await ws_manager.connect_repo(repository_id, websocket)
    logger.info("WebSocket connected", repository_id=repository_id)
    redis_task = asyncio.create_task(_forward_redis_channel(websocket, f"repo:{repository_id}"))
    try:
        await websocket.send_json({"type": "repo_ws_connected", "repository_id": repository_id})
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "ack", "payload": data})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected", repository_id=repository_id)
    finally:
        redis_task.cancel()
        try:
            await redis_task
        except (asyncio.CancelledError, Exception):
            pass
        ws_manager.disconnect_repo(repository_id, websocket)
