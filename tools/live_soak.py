"""Long-running read-only soak on an already indexed real repository.

This script never creates repositories or calls paid AI providers. Run against
a local development instance or a specifically authorized isolated staging target.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import time
from urllib.parse import urlsplit

import httpx


def run(origin: str, repository: str, seconds: int, output: Path) -> None:
    if urlsplit(origin).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Use a local isolated API instance.")
    base = origin.rstrip("/") + "/api/v1"
    with httpx.Client(base_url=base, timeout=15) as client:
        latest = client.get(f"/repositories/{repository}/graph/summary")
        latest.raise_for_status()
        graph = latest.json()
        if not graph.get("nodes") or not graph.get("edges"):
            raise RuntimeError("A populated real repository is required")
        paths = [
            f"/repositories/{repository}/metrics",
            f"/repositories/{repository}/graph/summary",
            f"/repositories/{repository}/git/commits",
            f"/repositories/{repository}/git/hotspots",
            f"/repositories/{repository}/symbols",
        ]
        start = time.monotonic()
        samples: list[float] = []
        statuses: Counter[int] = Counter()
        failures = 0

        def snapshot(complete: bool) -> None:
            ordered = sorted(samples)
            result = {
                "complete": complete, "repository_id": repository,
                "elapsed_s": round(time.monotonic()-start,2), "target_s":seconds,
                "requests":len(samples), "failures":failures, "status_counts":dict(statuses),
                **{f"p{p}_ms": round(ordered[math.ceil(len(ordered)*p/100)-1],2)
                   for p in (50,95,99) if ordered},
            }
            with output.open("a",encoding="utf8") as f:
                f.write(json.dumps(result)+"\n")

        while time.monotonic()-start < seconds:
            begun = time.monotonic()
            path = paths[len(samples) % len(paths)]
            try:
                res = client.get(path)
                statuses[res.status_code] += 1
                if res.status_code != 200:
                    failures += 1
                elif path.endswith("/graph/summary") and res.json() != graph:
                    failures += 1
            except httpx.HTTPError:
                failures += 1
            samples.append((time.monotonic()-begun)*1000)
            if len(samples) % 30 == 1:
                snapshot(False)
            time.sleep(max(0, min(2-(time.monotonic()-begun),seconds-(time.monotonic()-start))))
        snapshot(True)
        if failures:
            raise SystemExit(1)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--origin",default="http://127.0.0.1:8000")
    parser.add_argument("--repository",required=True)
    parser.add_argument("--seconds",type=int,default=7200)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    run(args.origin,args.repository,args.seconds,args.output)
