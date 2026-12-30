import sys

if sys.platform == "win32":
    try:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        if hasattr(sys.stderr, "reconfigure"):
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.core.exceptions import RepoGenomeError
from app.core.telemetry import CONTENT_TYPE_LATEST, generate_latest, setup_telemetry
from app.infrastructure.postgres.session import init_db
from app.middleware.security_headers_middleware import SecurityHeadersMiddleware
from app.middleware.request_size_middleware import RequestSizeMiddleware
from app.middleware.rate_limit_middleware import RateLimitMiddleware
from app.middleware.logging_middleware import LoggingMiddleware
from app.middleware.request_id import RequestIdMiddleware
from app.api.v1 import (
    auth, users, repositories, indexes, jobs, graph,
    symbols, dependencies, impact, risks, git, webhooks, ws, chat, health,
    organizations, queries, audit, architecture
)
from app.core.dependencies import require_auth_in_production

@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings.validate_production_secrets()
    if settings.otel.enabled:
        setup_telemetry(settings.otel.endpoint, settings.otel.service_name, enabled=True)
    await init_db()
    try:
        yield
    finally:
        from app.infrastructure.neo4j.driver import close_driver
        from app.infrastructure.postgres.session import dispose_engine
        from app.infrastructure.redis.client import close_redis_pool

        for closer in (close_driver, close_redis_pool, dispose_engine):
            try:
                await closer()
            except Exception:
                pass

app = FastAPI(title="RepoGenome API", version="1.0.0", lifespan=lifespan)

@app.exception_handler(RepoGenomeError)
async def repogenome_error_handler(request: Request, exc: RepoGenomeError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )

# Security & observability middleware (registered in reverse order — last added is outermost)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(RequestSizeMiddleware)
app.add_middleware(RateLimitMiddleware)
app.add_middleware(LoggingMiddleware)
app.add_middleware(RequestIdMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.security.cors_origins if hasattr(settings.security, 'cors_origins') else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(organizations.router, prefix="/api/v1/organizations", tags=["Organizations"])
_prod_auth = [Depends(require_auth_in_production)]
app.include_router(repositories.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(indexes.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(jobs.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(graph.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(architecture.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(symbols.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(dependencies.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(impact.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(risks.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(git.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(webhooks.router, prefix="/api/v1")
app.include_router(ws.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(queries.router, prefix="/api/v1", dependencies=_prod_auth)
app.include_router(audit.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1/health", tags=["Health"])

@app.get("/metrics")
async def prometheus_metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)

@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}
