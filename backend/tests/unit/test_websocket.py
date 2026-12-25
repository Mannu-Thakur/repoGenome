from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.core.security import create_access_token, create_refresh_token
from app.main import app


def test_live_websocket_allows_missing_token_in_development(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    client = TestClient(app)
    with client.websocket_connect("/api/v1/ws/live") as ws:
        assert ws.receive_json() == {"type": "connection_established", "status": "connected"}
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "pong", "payload": "ping"}


def test_live_websocket_accepts_valid_access_token() -> None:
    token = create_access_token("ws-test-user")
    client = TestClient(app)
    with client.websocket_connect(f"/api/v1/ws/live?token={token}") as ws:
        assert ws.receive_json() == {"type": "connection_established", "status": "connected"}


@pytest.mark.parametrize(
    "token_query",
    [
        "token=",
        "token=%20%20",
        "token=invalid.token.value",
    ],
)
def test_live_websocket_rejects_malformed_or_empty_token(token_query: str) -> None:
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/ws/live?{token_query}"):
            pass
    assert exc_info.value.code == 4001


def test_live_websocket_rejects_expired_token() -> None:
    expired = create_access_token("ws-test-user", expires_delta=timedelta(minutes=-5))
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/ws/live?token={expired}"):
            pass
    assert exc_info.value.code == 4001


def test_live_websocket_rejects_refresh_token() -> None:
    refresh = create_refresh_token("ws-test-user")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect(f"/api/v1/ws/live?token={refresh}"):
            pass
    assert exc_info.value.code == 4001


def test_live_websocket_requires_token_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws/live"):
            pass
    assert exc_info.value.code == 4001


def test_repository_websocket_allows_missing_token_in_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    repo_id = "repo-123"
    client = TestClient(app)
    with client.websocket_connect(f"/api/v1/ws/repositories/{repo_id}") as ws:
        assert ws.receive_json() == {"type": "repo_ws_connected", "repository_id": repo_id}
        ws.send_text("hello")
        assert ws.receive_json() == {"type": "ack", "payload": "hello"}


def test_repository_websocket_accepts_valid_access_token() -> None:
    token = create_access_token("ws-test-user")
    repo_id = "repo-456"
    client = TestClient(app)
    with client.websocket_connect(f"/api/v1/ws/repositories/{repo_id}?token={token}") as ws:
        assert ws.receive_json() == {"type": "repo_ws_connected", "repository_id": repo_id}


def test_repository_websocket_rejects_invalid_token() -> None:
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws/repositories/repo-456?token=bad"):
            pass
    assert exc_info.value.code == 4001


def test_repository_websocket_requires_token_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    client = TestClient(app)
    with pytest.raises(WebSocketDisconnect) as exc_info:
        with client.websocket_connect("/api/v1/ws/repositories/repo-456"):
            pass
    assert exc_info.value.code == 4001
