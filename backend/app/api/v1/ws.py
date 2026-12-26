import asyncio
from collections import defaultdict
from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
import structlog

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import verify_token

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSockets"])


class ConnectionManager:
    """Tracks live WebSocket connections for in-process real-time fan-out."""

    def __init__(self) -> None:
        self._live: set[WebSocket] = set()
        self._repos: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect_live(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self._live.add(websocket)

    def disconnect_live(self, websocket: WebSocket) -> None:
        self._live.discard(websocket)

    async def connect_repo(self, repository_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self._repos[repository_id].add(websocket)

    def disconnect_repo(self, repository_id: str, websocket: WebSocket) -> None:
        conns = self._repos.get(repository_id)
        if conns is not None:
            conns.discard(websocket)
            if not conns:
                self._repos.pop(repository_id, None)

    async def broadcast_live(self, payload: dict) -> None:
        stale: list[WebSocket] = []
        for ws in list(self._live):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect_live(ws)

    async def broadcast_repo(self, repository_id: str, payload: dict) -> None:
        stale: list[WebSocket] = []
        for ws in list(self._repos.get(repository_id, ())):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect_repo(repository_id, ws)
        await self.broadcast_live(payload)


ws_manager = ConnectionManager()


async def _forward_redis_channel(websocket: WebSocket, channel: str) -> None:
    """Best-effort bridge from Redis Pub/Sub to a connected WebSocket client."""
    try:
        from app.infrastructure.redis.pubsub import publisher

        async for event in publisher.subscribe_channel(channel, connect_timeout=0.3):
            await websocket.send_json(event)
    except asyncio.CancelledError:
        raise
    except Exception as err:
        logger.debug("Stopped Redis WebSocket bridge", channel=channel, error=str(err))


async def _authenticate_websocket(websocket: WebSocket, token: str | None) -> bool:
    """Verify JWT access token from query param before accepting the connection.

    In production, a valid access token is required. Outside production, missing
    tokens are allowed so local unauthenticated UI sessions stay connected, while
    any supplied token must be a valid access token or the socket closes with 4001.
    """
    if token is None:
        if settings.app_env == "production":
            await websocket.close(code=4001, reason="Missing authentication token")
            return False
        return True

    stripped_token = token.strip()
    if not stripped_token:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return False

    try:
        payload = verify_token(stripped_token)
    except AuthenticationError:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return False

    if payload.type != "access":
        await websocket.close(code=4001, reason="Invalid token type")
        return False

    return True


@router.websocket("/live")
async def global_live_websocket(
    websocket: WebSocket,
    token: str | None = Query(default=None),
) -> None:
    if not await _authenticate_websocket(websocket, token):
        return
    await ws_manager.connect_live(websocket)
    logger.info("Global live WebSocket connected")
    redis_task = asyncio.create_task(_forward_redis_channel(websocket, "repo:live"))
    try:
        await websocket.send_json({"type": "connection_established", "status": "connected"})
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "pong", "payload": data})
    except WebSocketDisconnect:
        logger.info("Global live WebSocket disconnected")
    finally:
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
) -> None:
    if not await _authenticate_websocket(websocket, token):
        return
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
