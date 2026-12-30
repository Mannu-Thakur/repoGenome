import asyncio
import uuid
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.exceptions import ConfigurationError
from app.core.security import create_access_token
from app.domain.models import User
from app.infrastructure.postgres.base import Base
from app.infrastructure.postgres.session import get_db
from app.main import app
from app.middleware.rate_limit_middleware import reset_rate_limits, resolve_rate_limit


def test_resolve_rate_limit_tiers():
    b_login, lim_login, win_login = resolve_rate_limit("/api/v1/auth/login", "POST")
    assert (b_login, lim_login, win_login) == ("login", 10, 60)

    b_reg, _, _ = resolve_rate_limit("/api/v1/auth/register", "POST")
    assert b_reg == "login"

    b_idx, lim_idx, win_idx = resolve_rate_limit(f"/api/v1/repositories/{uuid.uuid4()}/indexes", "POST")
    assert (b_idx, lim_idx, win_idx) == ("index", 5, 3600)

    b_q, lim_q, win_q = resolve_rate_limit(f"/api/v1/repositories/{uuid.uuid4()}/query", "POST")
    assert (b_q, lim_q, win_q) == ("ai_query", 30, 3600)

    b_msg, _, _ = resolve_rate_limit(f"/api/v1/chat/sessions/{uuid.uuid4()}/messages", "POST")
    assert b_msg == "ai_query"

    b_api, lim_api, win_api = resolve_rate_limit("/api/v1/repositories", "GET")
    assert (b_api, lim_api, win_api) == ("api", 200, 60)


def test_rate_limit_in_memory_fallback_and_exempt_health(monkeypatch: pytest.MonkeyPatch):
    reset_rate_limits()
    monkeypatch.setattr(settings.rate_limits, "login", "2/minute")

    async def isolated_db():
        engine = create_async_engine("sqlite+aiosqlite:///:memory:")
        try:
            async with engine.begin() as conn:
                await conn.run_sync(User.__table__.create)
            async with AsyncSession(engine) as session:
                yield session
        finally:
            await engine.dispose()

    monkeypatch.setitem(app.dependency_overrides, get_db, isolated_db)
    client = TestClient(app)

    try:
        with patch("app.infrastructure.redis.client.get_redis_client", return_value=None):
            r1 = client.post("/api/v1/auth/login", json={"email": "bad@example.com", "password": "wrong"})
            assert r1.headers["X-RateLimit-Limit"] == "2"
            assert r1.headers["X-RateLimit-Remaining"] == "1"

            r2 = client.post("/api/v1/auth/login", json={"email": "bad@example.com", "password": "wrong"})
            assert r2.headers["X-RateLimit-Remaining"] == "0"

            r3 = client.post("/api/v1/auth/login", json={"email": "bad@example.com", "password": "wrong"})
            assert r3.status_code == 429
            assert r3.headers["Retry-After"] == "60"
            assert r3.headers["X-RateLimit-Remaining"] == "0"

            # Health endpoint remains exempt
            assert client.get("/health").status_code == 200
    finally:
        reset_rate_limits()


def test_request_size_and_security_headers_middleware():
    reset_rate_limits()
    client = TestClient(app)

    try:
        # Non-upload JSON endpoint capped at 10MB
        too_big = client.post(
            "/api/v1/auth/login",
            content=b"{}",
            headers={"Content-Type": "application/json", "Content-Length": str(11 * 1024 * 1024)},
        )
        assert too_big.status_code == 413

        # Negative Content-Length rejected cleanly
        neg = client.post(
            "/api/v1/auth/login",
            content=b"{}",
            headers={"Content-Type": "application/json", "Content-Length": "-5"},
        )
        assert neg.status_code == 400

        # API route includes strict CSP and security headers
        api_res = client.get("/health")
        assert api_res.status_code == 200
        assert api_res.headers["Content-Security-Policy"] == "default-src 'none'; frame-ancestors 'none'"
        assert api_res.headers["Permissions-Policy"] == "geolocation=(), microphone=(), camera=()"
        assert api_res.headers["X-Permitted-Cross-Domain-Policies"] == "none"

        # Swagger UI route omits strict default-src 'none' CSP so docs render
        docs_res = client.get("/docs")
        assert docs_res.status_code == 200
        assert "Content-Security-Policy" not in docs_res.headers
    finally:
        reset_rate_limits()


def test_validate_production_secrets_rejects_short_keys(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings.security, "secret_key", "short-custom-key")
    monkeypatch.setattr(settings.security, "jwt_secret_key", "x" * 32)
    with pytest.raises(ConfigurationError, match="secret_key"):
        settings.validate_production_secrets()

    monkeypatch.setattr(settings.security, "secret_key", "a" * 32)
    monkeypatch.setattr(settings.security, "jwt_secret_key", "b" * 32)
    settings.validate_production_secrets()


def test_superuser_nonexistent_org_returns_404_on_projects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    reset_rate_limits()
    db_file = tmp_path / "phase12_super.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file.as_posix()}", echo=False)
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    admin_id = uuid.uuid4()

    async def _seed():
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with session_factory() as session:
            session.add(
                User(
                    id=admin_id,
                    email="super@t.dev",
                    full_name="Super",
                    hashed_password="h",
                    is_active=True,
                    is_superuser=True,
                )
            )
            await session.commit()

    asyncio.run(_seed())

    async def _override_db():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(settings, "app_env", "development")
    app.dependency_overrides[get_db] = _override_db
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token(str(admin_id))}"}

    try:
        missing_org = uuid.uuid4()
        assert client.get(f"/api/v1/organizations/{missing_org}/projects", headers=headers).status_code == 404
        assert client.post(
            f"/api/v1/organizations/{missing_org}/projects",
            json={"name": "Orphan"},
            headers=headers,
        ).status_code == 404
    finally:
        app.dependency_overrides.clear()
        reset_rate_limits()
        asyncio.run(engine.dispose())
