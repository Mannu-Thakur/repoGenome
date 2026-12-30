from fastapi import APIRouter
from fastapi.responses import JSONResponse
from app.core.config import settings
import os
import asyncio
from app.infrastructure.postgres.session import check_db_health, get_engine
from app.infrastructure.neo4j.driver import check_neo4j_health
from app.infrastructure.redis.client import check_redis_health

router = APIRouter()

@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}

async def _get_live_dependencies() -> tuple[str, dict[str, dict[str, str | float]]]:
    results = await asyncio.gather(
        check_db_health(),
        check_neo4j_health(),
        check_redis_health(),
        return_exceptions=True
    )
    
    def _parse_res(res: object) -> dict[str, str | float]:
        if isinstance(res, tuple) and len(res) == 2:
            is_ok, lat = res
            if is_ok:
                return {"status": "ok", "latency_ms": max(0.1, round(lat, 2))}
            return {"status": "degraded", "latency_ms": 0}
        return {"status": "offline", "latency_ms": 0}

    deps = {
        "postgres": _parse_res(results[0]),
        "neo4j": _parse_res(results[1]),
        "redis": _parse_res(results[2]),
    }
    database_ok = deps["postgres"]["status"] == "ok"
    required_ok = (
        database_ok and get_engine().dialect.name == "postgresql"
        and deps["neo4j"]["status"] == "ok" and deps["redis"]["status"] == "ok"
    )
    status = "ok" if (database_ok if settings.app_env == "development" else required_ok) else "degraded"
    return status, deps

@router.get("/ready")
async def readiness() -> JSONResponse:
    status, deps = await _get_live_dependencies()
    code = 200 if status == "ok" else 503
    return JSONResponse(status_code=code, content={"status": status, "dependencies": deps, "database_engine": get_engine().dialect.name})

@router.get("/version")
async def version() -> dict[str, str]:
    build_time = os.environ.get("BUILD_INFO", "unknown")
    return {
        "version": "1.0.0",
        "environment": settings.app_env,
        "build_time": build_time
    }

@router.get("/dependencies")
async def dependencies() -> dict[str, object]:
    status, deps = await _get_live_dependencies()
    return {"status": status, "dependencies": deps, "database_engine": get_engine().dialect.name}

