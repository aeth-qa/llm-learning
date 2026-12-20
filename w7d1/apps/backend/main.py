# apps/backend/main.py
import os
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from openai import OpenAI

from db import init_db
from notes import (create_note, list_notes, get_note,
                   update_note, delete_note, count_notes,
                   semantic_search, backfill_embeddings)
from agent import run_agent
from tools import TOOLS_MAP
from metrics import log_llm_call, get_summary

class UTF8JSONResponse(JSONResponse):
    media_type = "application/json; charset=utf-8"


app = FastAPI(default_response_class=UTF8JSONResponse)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
MODEL = "deepseek-chat"


@app.on_event("startup")
def startup():
    init_db()
    n = backfill_embeddings()
    if n:
        print(f"[startup] backfilled embeddings: {n} notes")


# ─── AI /ask ────────────────────────────────────────────────
class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    model: str


@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    import time
    t0 = time.time()
    try:
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": req.question}],
            temperature=0.0,
            max_tokens=1000,
        )
        latency_ms = int((time.time() - t0) * 1000)
        u = resp.usage
        log_llm_call(endpoint="/ask", model=MODEL,
                     prompt_tokens=u.prompt_tokens,
                     completion_tokens=u.completion_tokens,
                     latency_ms=latency_ms)
        return AskResponse(
            answer=resp.choices[0].message.content.strip(),
            model=MODEL,
        )
    except Exception as e:
        latency_ms = int((time.time() - t0) * 1000)
        log_llm_call(endpoint="/ask", model=MODEL, prompt_tokens=0,
                     completion_tokens=0, latency_ms=latency_ms,
                     error=f"{type(e).__name__}: {str(e)[:200]}")
        raise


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
def http_agent(req: AgentRequest):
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