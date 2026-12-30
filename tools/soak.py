"""Exercise real ASGI middleware and SQLite using synthetic data only.

Run from the repository root. Output includes periodic checkpoints so a stopped
process is distinguishable from a successful sustained run.
"""
import argparse
import asyncio
import json
import logging
import math
import os
from pathlib import Path
import sys
import tempfile
import time
import tracemalloc

import httpx


async def run(seconds: int, output: Path) -> None:
    from app.infrastructure.postgres.base import Base
    from app.infrastructure.postgres.session import dispose_engine, get_engine
    from app.main import app

    async with get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    tracemalloc.start()
    start = time.monotonic()
    cpu = time.process_time()
    latencies = []
    errors = 0
    def snapshot(done: bool) -> None:
        ordered = sorted(latencies)
        summary = {
            "complete": done,
            "target_s": seconds,
            "elapsed_s": round(time.monotonic() - start, 2),
            "cpu_s": round(time.process_time() - cpu, 3),
            "requests": len(latencies),
            "errors": errors,
            "python_bytes": tracemalloc.get_traced_memory()[0],
            "peak_python_bytes": tracemalloc.get_traced_memory()[1],
            **{f"p{p}_ms": ordered[math.ceil(p / 100 * len(ordered)) - 1] for p in (50, 95, 99)},
        }
        with output.open("a", encoding="utf8") as stream:
            print(json.dumps(summary), file=stream)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://local") as c:
        while time.monotonic() - start < seconds:
            now = time.monotonic()
            url = "/api/v1/repositories" if len(latencies) % 2 else "/api/v1/health/live"
            try:
                res = await asyncio.wait_for(c.get(url), timeout=10)
                if res.status_code != 200 or not isinstance(res.json(), (dict, list)):
                    errors += 1
            except (TimeoutError, httpx.HTTPError):
                errors += 1
            latencies.append(round((time.monotonic() - now) * 1000, 3))
            if len(latencies) % 60 == 1:
                snapshot(False)
            await asyncio.sleep(max(0, min(1 - (time.monotonic() - now), seconds - time.monotonic() + start)))
    snapshot(True)
    await dispose_engine()
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--seconds", type=int, default=7200, choices=range(1, 86401), metavar="SECONDS")
    args.add_argument("--output", type=Path, required=True)
    options = args.parse_args()
    path = options.output.absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    previous = Path.cwd()
    with tempfile.TemporaryDirectory() as work:
        try:
            os.chdir(work)
            os.environ.update(DATABASE_URL="sqlite+aiosqlite:///./soak.db",
                              APP_ENV="development", REDIS_URL="", OTEL_ENABLED="false")
            logging.disable(logging.CRITICAL)
            asyncio.run(run(options.seconds, path))
        finally:
            os.chdir(previous)
