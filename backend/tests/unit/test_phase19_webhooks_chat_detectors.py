import asyncio
import hashlib
import hmac
import os
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi import HTTPException

from app.analysis.api_analysis.detector import FrameworkDetector
from app.analysis.database_analysis.detector import DatabaseDetector
from app.api.v1 import chat as chat_module
from app.api.v1.queries import QueryRequest, execute_query
from app.api.v1.webhooks import github_webhook
from app.application.services.dependency_service import _fetch_by_ids
from app.core.config import settings


def _make_request(body: bytes, headers: dict[str, str]):
    async def _body():
        return body

    return SimpleNamespace(headers=headers, body=_body)


def test_webhook_verifies_signature_before_parsing_json():
    bad_body = b"{not-valid-json"
    req_bad_sig = _make_request(bad_body, {"X-Hub-Signature-256": "sha256=deadbeef"})
    with patch.object(settings.github, "app_webhook_secret", "top-secret"):
        with pytest.raises(HTTPException) as exc:
            asyncio.run(github_webhook(req_bad_sig))
    assert exc.value.status_code == 401

    good_sig = "sha256=" + hmac.new(b"top-secret", bad_body, hashlib.sha256).hexdigest()
    req_bad_json = _make_request(bad_body, {"X-Hub-Signature-256": good_sig, "X-GitHub-Event": "push"})
    with patch.object(settings.github, "app_webhook_secret", "top-secret"):
        with pytest.raises(HTTPException) as json_exc:
            asyncio.run(github_webhook(req_bad_json))
    assert json_exc.value.status_code == 400


def test_webhook_rejects_non_object_json():
    array_body = b"[1, 2, 3]"
    sig = "sha256=" + hmac.new(b"top-secret", array_body, hashlib.sha256).hexdigest()
    req = _make_request(array_body, {"X-Hub-Signature-256": sig, "X-GitHub-Event": "ping"})
    with patch.object(settings.github, "app_webhook_secret", "top-secret"):
        with pytest.raises(HTTPException) as exc:
            asyncio.run(github_webhook(req))
    assert exc.value.status_code == 400
    assert "object" in exc.value.detail.lower()


def test_chat_filters_before_limit_and_rejects_whitespace():
    chat_module.SESSION_REPO_MAP.clear()
    other_repo = uuid.uuid4()
    target_repo = uuid.uuid4()
    chat_module.SESSION_REPO_MAP[uuid.uuid4()] = other_repo
    chat_module.SESSION_REPO_MAP[uuid.uuid4()] = other_repo
    target_sid = uuid.uuid4()
    chat_module.SESSION_REPO_MAP[target_sid] = target_repo

    try:
        with patch("app.api.v1.chat.ensure_repository_access", AsyncMock(return_value=None)):
            sessions = asyncio.run(
                chat_module.list_chat_sessions(
                    repository_id=target_repo,
                    limit=1,
                    db=MagicMock(),
                    current_user=None,
                )
            )
            assert [s.session_id for s in sessions] == [target_sid]

            fake_db = SimpleNamespace(
                execute=AsyncMock(return_value=SimpleNamespace(scalars=lambda: SimpleNamespace(first=lambda: None)))
            )
            with pytest.raises(HTTPException) as exc:
                asyncio.run(
                    chat_module.send_chat_message(
                        session_id=target_sid,
                        request=chat_module.ChatMessageRequest(message="   "),
                        ai_service=MagicMock(),
                        db=fake_db,
                        current_user=None,
                    )
                )
            assert exc.value.status_code == 422
    finally:
        chat_module.SESSION_REPO_MAP.clear()


def test_execute_query_rejects_whitespace_only():
    with patch("app.api.v1.queries.ensure_repository_access", AsyncMock(return_value=None)):
        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                execute_query(
                    repository_id=uuid.uuid4(),
                    request=QueryRequest(query="   \t  "),
                    ai_service=MagicMock(),
                    db=MagicMock(),
                    current_user=None,
                )
            )
    assert exc.value.status_code == 422


def test_fetch_by_ids_chunks_over_sqlite_limit():
    from app.domain.models import Symbol

    seen_calls = 0

    async def _execute(_stmt):
        nonlocal seen_calls
        seen_calls += 1
        return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: [seen_calls]))

    fake_session = SimpleNamespace(execute=_execute)
    ids = [uuid.uuid4() for _ in range(950)]
    rows = asyncio.run(_fetch_by_ids(fake_session, Symbol, ids))
    assert seen_calls == 3
    assert rows == [1, 2, 3]


def test_detectors_ignore_dirs_and_symlinks(tmp_path: Path):
    ws = tmp_path / "ws"
    (ws / "node_modules").mkdir(parents=True)
    (ws / "node_modules" / "package.json").write_text('{"dependencies":{"express":"4"}}', encoding="utf-8")
    (ws / "node_modules" / "pyproject.toml").write_text("sqlalchemy", encoding="utf-8")
    (ws / "package.json").write_text('{"dependencies":{"@nestjs/core":"10"}}', encoding="utf-8")
    (ws / "pyproject.toml").write_bytes(b"sqlalchemy\xff\xfe")

    outside = tmp_path / "outside.toml"
    outside.write_text("fastapi", encoding="utf-8")
    link_dir = ws / "sub"
    link_dir.mkdir()
    created_link = False
    try:
        os.symlink(outside, link_dir / "pyproject.toml")
        created_link = True
    except (OSError, NotImplementedError):
        created_link = False

    frameworks = asyncio.run(FrameworkDetector().detect_frameworks(str(ws)))
    assert "nestjs" in frameworks
    assert "express" not in frameworks
    if created_link:
        assert "fastapi" not in frameworks

    db_fws = asyncio.run(DatabaseDetector().detect_database_frameworks(str(ws)))
    assert db_fws == ["sqlalchemy"]
