import uuid
import asyncio
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
import structlog

logger = structlog.get_logger(__name__)

router = APIRouter(prefix="/ws", tags=["WebSockets"])

@router.websocket("/live")
async def global_live_websocket(websocket: WebSocket):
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
async def repository_websocket(websocket: WebSocket, repository_id: uuid.UUID):
    await websocket.accept()
    logger.info("WebSocket connected", repository_id=str(repository_id))
    try:
        await websocket.send_json({"type": "repo_ws_connected", "repository_id": str(repository_id)})
        while True:
            data = await websocket.receive_text()
            await websocket.send_json({"type": "ack", "payload": data})
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected", repository_id=str(repository_id))

