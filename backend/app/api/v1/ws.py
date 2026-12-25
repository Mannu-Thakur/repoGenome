from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
import structlog

from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import verify_token

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSockets"])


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
    await websocket.accept()
    logger.info("Global live WebSocket connected")
    try:
        await websocket.send_json({"type": "connection_established", "status": "connected"})
        while True:
            # Maintain active heartbeat / receive ping or message from client
            data = await websocket.receive_text()
            await websocket.send_json({"type": "pong", "payload": data})
    except WebSocketDisconnect:
        logger.info("Global live WebSocket disconnected")


@router.websocket("/repositories/{repository_id}")
async def repository_websocket(
    websocket: WebSocket,
    repository_id: str,
    token: str | None = Query(default=None),
) -> None:
    if not await _authenticate_websocket(websocket, token):
        return
    await websocket.accept()
    logger.info("WebSocket connected", repository_id=repository_id)
    try:
        await websocket.send_json({"type": "repo_ws_connected", "repository_id": repository_id})
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "ack", "payload": data})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected", repository_id=repository_id)
