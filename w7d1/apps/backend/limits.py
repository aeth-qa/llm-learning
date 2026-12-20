# apps/backend/limits.py
import os
import time
from collections import defaultdict
from datetime import datetime, timezone

from fastapi import HTTPException, Request

from metrics import get_summary

RATE_LIMIT_PER_MIN = int(os.environ.get("RATE_LIMIT_PER_MIN", "30"))
DAILY_BUDGET_USD = float(os.environ.get("DAILY_BUDGET_USD", "1.0"))
_BUCKET: dict[str, list[float]] = defaultdict(list)


def check_rate(request: Request) -> None:
    ip = request.client.host if request.client else "unknown"
    now = time.time()
    bucket = _BUCKET[ip]
    bucket[:] = [t for t in bucket if now - t < 60]
    if len(bucket) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(
            429,
            f"rate limit exceeded: {RATE_LIMIT_PER_MIN} req/min",
        )
    bucket.append(now)


def check_budget() -> None:
    since = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ).isoformat(timespec="seconds")
    m = get_summary(since=since)
    cost = m["total"]["cost_usd"]
    if cost >= DAILY_BUDGET_USD:
        raise HTTPException(
            429,
            f"daily budget exceeded: ${cost:.4f} >= ${DAILY_BUDGET_USD}",
        )