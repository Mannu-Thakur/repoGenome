import sys
import io

if sys.platform == "win32":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
    except Exception:
        pass

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.infrastructure.postgres.session import init_db
from app.api.v1 import (
    auth, users, repositories, indexes, jobs, graph, 
    symbols, dependencies, impact, risks, git, webhooks, ws, chat, health
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield

app = FastAPI(title="RepoGenome API", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1/auth", tags=["Auth"])
app.include_router(users.router, prefix="/api/v1/users", tags=["Users"])
app.include_router(repositories.router, prefix="/api/v1")
app.include_router(indexes.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(graph.router, prefix="/api/v1")
app.include_router(symbols.router, prefix="/api/v1")
app.include_router(dependencies.router, prefix="/api/v1")
app.include_router(impact.router, prefix="/api/v1")
app.include_router(risks.router, prefix="/api/v1")
app.include_router(git.router, prefix="/api/v1")
app.include_router(webhooks.router, prefix="/api/v1")
app.include_router(ws.router, prefix="/api/v1")
app.include_router(chat.router, prefix="/api/v1")
app.include_router(health.router, prefix="/api/v1/health", tags=["Health"])

@app.get("/health")
async def health_check():
    return {"status": "healthy"}

