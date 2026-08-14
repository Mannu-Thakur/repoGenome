import uuid
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
import structlog
from app.core.security import verify_token
from app.core.exceptions import AuthenticationError

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSockets"])

async def _authenticate_websocket(websocket: WebSocket, token: str | None) -> bool:
    """Verify JWT token from query param before accepting the WebSocket connection.
    Returns True if authenticated, closes with 4001 and returns False otherwise."""
    if not token:
        await websocket.close(code=4001, reason="Missing authentication token")
        return False
    try:
        verify_token(token)
        return True
    except AuthenticationError:
        await websocket.close(code=4001, reason="Invalid or expired token")
        return False

@router.websocket("/live")
async def global_live_websocket(websocket: WebSocket, token: str | None = Query(default=None)):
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
async def repository_websocket(websocket: WebSocket, repository_id: str, token: str | None = Query(default=None)):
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
