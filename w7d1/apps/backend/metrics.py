# apps/backend/metrics.py
from datetime import datetime, timezone
from typing import Optional

from db import get_conn

PRICE_IN = 0.27   # USD per 1M
PRICE_OUT = 1.10  # USD per 1M


def log_llm_call(endpoint: str, model: str, prompt_tokens: int,
                 completion_tokens: int, latency_ms: int,
                 tool_calls_count: int = 0, error: Optional[str] = None,
                 cache_hit: bool = False):
    cost = (prompt_tokens / 1_000_000 * PRICE_IN +
            completion_tokens / 1_000_000 * PRICE_OUT)
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO llm_calls (ts, endpoint, model, prompt_tokens, "
            "completion_tokens, total_tokens, cost_usd, latency_ms, "
            "tool_calls_count, error, cache_hit) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (ts, endpoint, model, prompt_tokens, completion_tokens,
             prompt_tokens + completion_tokens, cost, latency_ms,
             tool_calls_count, error, 1 if cache_hit else 0),
        )
        conn.commit()


def get_summary(since: Optional[str] = None) -> dict:
    where = "WHERE ts >= ?" if since else ""
    params = [since] if since else []
    with get_conn() as conn:
        tot = conn.execute(
            f"SELECT COUNT(*) c, COALESCE(SUM(cost_usd),0) cost, "
            f"COALESCE(SUM(total_tokens),0) tokens, "
            f"COALESCE(AVG(latency_ms),0) avg_lat, "
            f"COALESCE(SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END),0) errors, "
            f"COALESCE(SUM(cache_hit),0) cache_hits "
            f"FROM llm_calls {where}", params
        ).fetchone()

        by_ep = conn.execute(
            f"SELECT endpoint, COUNT(*) c, COALESCE(SUM(cost_usd),0) cost, "
            f"COALESCE(AVG(latency_ms),0) avg_lat, "
            f"COALESCE(SUM(CASE WHEN error IS NOT NULL THEN 1 ELSE 0 END),0) errors "
            f"FROM llm_calls {where} GROUP BY endpoint", params
        ).fetchall()

        by_model = conn.execute(
            f"SELECT model, COUNT(*) c, COALESCE(SUM(cost_usd),0) cost "
            f"FROM llm_calls {where} GROUP BY model", params
        ).fetchall()

        top_tools = conn.execute(
            f"SELECT endpoint, SUM(tool_calls_count) tools "
            f"FROM llm_calls {where} GROUP BY endpoint "
            f"HAVING tools > 0 ORDER BY tools DESC", params
        ).fetchall()

        slowest = conn.execute(
            f"SELECT ts, endpoint, latency_ms, prompt_tokens, completion_tokens, "
            f"cost_usd, error FROM llm_calls {where} "
            f"ORDER BY latency_ms DESC LIMIT 5", params
        ).fetchall()

        most_expensive = conn.execute(
            f"SELECT ts, endpoint, cost_usd, prompt_tokens, completion_tokens "
            f"FROM llm_calls {where} ORDER BY cost_usd DESC LIMIT 5", params
        ).fetchall()

        recent_errors = conn.execute(
            f"SELECT ts, endpoint, error FROM llm_calls {where} "
            f"AND error IS NOT NULL ORDER BY ts DESC LIMIT 5"
            if since else
            f"SELECT ts, endpoint, error FROM llm_calls "
            f"WHERE error IS NOT NULL ORDER BY ts DESC LIMIT 5",
            params
        ).fetchall()

    return {
        "total": {
            "calls": tot["c"],
            "cost_usd": round(tot["cost"], 6),
            "tokens": tot["tokens"],
            "avg_latency_ms": round(tot["avg_lat"], 1),
            "errors": tot["errors"],
            "error_rate": round(tot["errors"] / tot["c"], 3) if tot["c"] else 0.0,
            "cache_hits": tot["cache_hits"],
        },
        "by_endpoint": [dict(r) for r in by_ep],
        "by_model": [dict(r) for r in by_model],
        "tool_usage": [dict(r) for r in top_tools],
        "slowest": [dict(r) for r in slowest],
        "most_expensive": [dict(r) for r in most_expensive],
        "recent_errors": [dict(r) for r in recent_errors],
    }