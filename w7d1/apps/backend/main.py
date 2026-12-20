# apps/backend/main.py
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from db import init_db
from notes import (create_note, list_notes, get_note,
                   update_note, delete_note, count_notes,
                   semantic_search, backfill_embeddings)
from agent import run_agent
from tools import TOOLS_MAP
from metrics import log_llm_call, get_summary
import asyncio
from datetime import datetime
import httpx
from observer import observer_ask, observer_report, check_alerts
from fastapi import Request
import cache
import limits
from daily import get_daily


class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


app = FastAPI(default_response_class=UTF8JSONResponse)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

from llm_client import call_llm, MODEL


@app.on_event("startup")
def startup():
    init_db()
    n = backfill_embeddings()
    if n:
        print(f"[startup] backfilled embeddings: {n} notes")


# ─── AI /ask ────────────────────────────────────────────────
class AskRequest(BaseModel):
    question: str
    force_fail: bool = False


class AskResponse(BaseModel):
    answer: str
    model: str


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest, request: Request):
    import time
    limits.check_rate(request)
    limits.check_budget()

    if req.force_fail:
        # тест: симулировать отказ LLM
        raise HTTPException(503, "LLM unavailable: forced failure (test)")

    cached = cache.get("/ask", req.question)
    if cached:
        log_llm_call(endpoint="/ask", model=MODEL, prompt_tokens=0,
                     completion_tokens=0, latency_ms=0, cache_hit=True)
        return AskResponse(**cached)

    t0 = time.time()
    try:
        resp = call_llm([{"role": "user", "content": req.question}],
                        max_tokens=1000)
        latency_ms = int((time.time() - t0) * 1000)
        u = resp.usage
        log_llm_call(endpoint="/ask", model=MODEL,
                     prompt_tokens=u.prompt_tokens,
                     completion_tokens=u.completion_tokens,
                     latency_ms=latency_ms)
        answer = AskResponse(
            answer=resp.choices[0].message.content.strip(),
            model=MODEL,
        )
        cache.put("/ask", req.question, answer.model_dump())
        return answer
    except Exception as e:
        latency_ms = int((time.time() - t0) * 1000)
        log_llm_call(endpoint="/ask", model=MODEL, prompt_tokens=0,
                     completion_tokens=0, latency_ms=latency_ms,
                     error=f"{type(e).__name__}: {str(e)[:200]}")
        raise HTTPException(503, f"LLM unavailable: {type(e).__name__}")

# ─── Notes CRUD ─────────────────────────────────────────────
class CreateNoteRequest(BaseModel):
    title: str = Field(..., min_length=1)
    text: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list)


class UpdateNoteRequest(BaseModel):
    title: Optional[str] = None
    text: Optional[str] = None
    tags: Optional[list[str]] = None


@app.post("/notes")
def http_create_note(req: CreateNoteRequest):
    return create_note(req.title, req.text, req.tags)


@app.get("/notes")
def http_list_notes(tag: Optional[str] = None, q: Optional[str] = None):
    return list_notes(tag=tag, q=q)


# NOTE: specific routes (/count, /semantic_search) MUST come
# BEFORE /notes/{note_id}, otherwise FastAPI matches {note_id}
# first and tries to parse "semantic_search" as int.
@app.get("/notes/count")
def http_count_notes():
    return {"count": count_notes()}


@app.get("/notes/semantic_search")
def http_semantic_search(q: str, top_k: int = 5):
    return semantic_search(q, top_k=top_k)

@app.get("/notes/daily")
def http_daily_note():
    return get_daily()


@app.get("/notes/{note_id}")
def http_get_note(note_id: int):
    note = get_note(note_id)
    if not note:
        raise HTTPException(404, "note not found")
    return note


@app.put("/notes/{note_id}")
def http_update_note(note_id: int, req: UpdateNoteRequest):
    note = update_note(note_id, req.title, req.text, req.tags)
    if not note:
        raise HTTPException(404, "note not found")
    return note


@app.delete("/notes/{note_id}")
def http_delete_note(note_id: int):
    ok = delete_note(note_id)
    if not ok:
        raise HTTPException(404, "note not found")
    return {"deleted": True}


# ─── Agent ─────────────────────────────────────────────────
class AgentRequest(BaseModel):
    message: str = Field(..., min_length=1)


@app.post("/agent")
def http_agent(req: AgentRequest, request: Request):
    limits.check_rate(request)
    limits.check_budget()
    return run_agent(req.message)    
    
class ConfirmRequest(BaseModel):
    action: str
    args: dict = Field(default_factory=dict)


@app.post("/agent/confirm")
def http_agent_confirm(req: ConfirmRequest):
    fn = TOOLS_MAP.get(req.action)
    if fn is None:
        raise HTTPException(404, f"unknown action: {req.action}")
    args = dict(req.args)
    args["confirmed"] = True
    try:
        result = fn(**args)
    except TypeError as e:
        raise HTTPException(400, f"bad args for {req.action}: {e}")
    return {"action": req.action, "result": result}
    
# ─── Metrics ────────────────────────────────────────────────
@app.get("/metrics/summary")
def http_metrics_summary(since: Optional[str] = None):
    return get_summary(since=since)
    
# ─── Observer ───────────────────────────────────────────────
class ObserverRequest(BaseModel):
    question: str = Field(..., min_length=1)
    since: Optional[str] = None


@app.post("/observer")
def http_observer(req: ObserverRequest):
    return observer_ask(req.question, since=req.since)


@app.get("/observer/report")
def http_observer_report(since: Optional[str] = None):
    return observer_report(since=since)


@app.get("/observer/alerts")
def http_observer_alerts():
    return {"alerts": check_alerts()}


# ─── Scheduled report + alerts (background) ────────────────
async def _telegram_send(text: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat:
        return
    try:
        async with httpx.AsyncClient(timeout=15.0) as c:
            await c.post(f"https://api.telegram.org/bot{token}/sendMessage",
                         json={"chat_id": chat, "text": text[:4000]})
    except Exception as e:
        print(f"[TELEGRAM ERROR] {type(e).__name__}: {e}")


async def _report_loop():
    interval = int(os.environ.get("REPORT_INTERVAL_MIN", "60")) * 60
    # дать сервису стартовать
    await asyncio.sleep(15)
    while True:
        try:
            ts = datetime.now().isoformat(timespec="seconds")
            rep = observer_report()
            msg = f"[OBSERVER REPORT {ts}]\n{rep['report']}"
            print(msg)
            alerts = check_alerts()
            if alerts:
                alert_msg = f"[ALERT {ts}] {alerts}"
                print(alert_msg)
                await _telegram_send(alert_msg)
            await _telegram_send(msg)
        except Exception as e:
            print(f"[OBSERVER LOOP ERROR] {type(e).__name__}: {e}")
        await asyncio.sleep(interval)


@app.on_event("startup")
async def _start_report_loop():
    asyncio.create_task(_report_loop())
    
    
@app.get("/metrics/cache_stats")
def http_cache_stats():
    return cache.stats()


@app.get("/metrics/limits")
def http_limits():
    return {
        "rate_limit_per_min": limits.RATE_LIMIT_PER_MIN,
        "daily_budget_usd": limits.DAILY_BUDGET_USD,
    }