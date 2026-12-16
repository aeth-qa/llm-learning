# server.py
import json
import time

import httpx
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from config import (cloud_client, CLOUD_MODEL, OLLAMA_URL, LOCAL_MODEL,
                    PRICE_IN, PRICE_OUT)
from router import classify, should_escalate, PRIVATE_KEYWORDS

app = FastAPI()
_offline = False


class AskRequest(BaseModel):
    q: str
    force_offline: bool = False


def call_local(question, timeout=300):
    """Увеличенный timeout (300s) — модель на CPU может отвечать долго."""
    t0 = time.time()
    try:
        with httpx.Client(timeout=timeout) as c:
            r = c.post(f"{OLLAMA_URL}/api/generate", json={
                "model": LOCAL_MODEL,
                "prompt": question,
                "stream": False,
                "think": False,
            })
            r.raise_for_status()
            data = r.json()
        return {
            "answer": data.get("response", "").strip(),
            "eval_count": data.get("eval_count", 0),
            "wall_s": round(time.time() - t0, 2),
            "cost_usd": 0.0,
        }
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


def call_cloud(question, timeout=60):
    t0 = time.time()
    try:
        resp = cloud_client.chat.completions.create(
            model=CLOUD_MODEL,
            messages=[{"role": "user", "content": question}],
            temperature=0.0,
            max_tokens=1000,
        )
        wall = time.time() - t0
        u = resp.usage
        cost = (u.prompt_tokens / 1_000_000 * PRICE_IN +
                u.completion_tokens / 1_000_000 * PRICE_OUT)
        return {
            "answer": resp.choices[0].message.content.strip(),
            "prompt_tokens": u.prompt_tokens,
            "completion_tokens": u.completion_tokens,
            "cost_usd": round(cost, 6),
            "wall_s": round(wall, 2),
        }
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}


@app.get("/")
async def index():
    return HTMLResponse(HTML)


@app.post("/admin/offline")
async def set_offline(offline: bool = True):
    global _offline
    _offline = offline
    return {"offline": _offline}


@app.get("/status")
async def status():
    return {
        "offline": _offline,
        "local_model": LOCAL_MODEL,
        "cloud_model": CLOUD_MODEL,
    }


@app.post("/ask")
async def ask(body: AskRequest):
    global _offline
    if body.force_offline:
        _offline = True

    classification = classify(body.q)
    route = classification["route"]
    t0 = time.time()

    result = {
        "question": body.q,
        "classification": classification,
        "offline_at_start": _offline,
        "data_stayed_local": True,
    }

    # ─── local_only ──────────────────────────────────────────
    if route == "local_only":
        local = call_local(body.q)
        local["wall_s"] = local.get("wall_s", round(time.time() - t0, 2))
        result.update({
            "route_actual": "local",
            "model_used": LOCAL_MODEL,
            "reason": classification["reason"],
            "response": local,
        })
        return result

    # ─── cloud_only ──────────────────────────────────────────
    if route == "cloud_only":
        if _offline:
            local = call_local(body.q)
            result.update({
                "route_actual": "local (offline fallback)",
                "model_used": LOCAL_MODEL,
                "reason": classification["reason"] + " + offline",
                "response": local,
                "offline_fallback": True,
            })
            return result

        cloud = call_cloud(body.q)
        if "error" in cloud:
            _offline = True
            local = call_local(body.q)
            result.update({
                "route_actual": "local (cloud error)",
                "model_used": LOCAL_MODEL,
                "reason": f"cloud_error: {cloud['error'][:60]}",
                "response": local,
                "cloud_error": cloud["error"],
            })
            return result

        result.update({
            "route_actual": "cloud",
            "model_used": CLOUD_MODEL,
            "reason": classification["reason"],
            "response": cloud,
            "data_stayed_local": False,
        })
        return result

    # ─── try_local ───────────────────────────────────────────
    local = call_local(body.q)
    escalate, esc_reason = should_escalate(local)

    if not escalate:
        result.update({
            "route_actual": "local",
            "model_used": LOCAL_MODEL,
            "reason": f"{classification['reason']} (validation ok)",
            "response": local,
        })
        return result

    # HARD PRIVACY GUARD: если в тексте есть приватные корни —
    # НИКОГДА не эскалируем, даже если classify() промахнулся.
    # Belt-and-suspenders: основной классификатор + грубая проверка.
    low_q = body.q.lower()
    privacy_hits = [p for p in PRIVATE_KEYWORDS if p in low_q]
    if privacy_hits:
        result.update({
            "route_actual": "local (privacy guard — escalation blocked)",
            "model_used": LOCAL_MODEL,
            "reason": (f"would escalate: {esc_reason}, "
                       f"но privacy-guard держит: {privacy_hits[:3]}"),
            "response": local,
            "escalation_blocked_reason": esc_reason,
        })
        return result

    # Escalate to cloud
    if _offline:
        result.update({
            "route_actual": "local (offline, escalation blocked)",
            "model_used": LOCAL_MODEL,
            "reason": f"{classification['reason']} + would escalate: {esc_reason}",
            "response": local,
            "offline_fallback": True,
            "escalation_blocked_reason": esc_reason,
        })
        return result

    cloud = call_cloud(body.q)
    if "error" in cloud:
        _offline = True
        result.update({
            "route_actual": "local (cloud error on escalation)",
            "model_used": LOCAL_MODEL,
            "reason": f"escalation failed: {cloud['error'][:60]}",
            "response": local,
            "cloud_error": cloud["error"],
        })
        return result

    result.update({
        "route_actual": "cloud (escalated)",
        "model_used": CLOUD_MODEL,
        "reason": f"local_validation_failed: {esc_reason}",
        "response": cloud,
        "local_attempt": local,
        "data_stayed_local": False,
    })
    return result


HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Hybrid Local+Cloud</title>
  <style>
    body { font-family: system-ui; max-width: 900px; margin: 20px auto; padding: 20px; }
    h1 { font-size: 1.3em; }
    #status { padding: 8px 14px; border-radius: 8px; margin-bottom: 14px; font-weight: 600; }
    .online { background: #e8f5e9; color: #2e7d32; }
    .offline { background: #ffebee; color: #c62828; }
    #chat { border: 1px solid #ddd; border-radius: 8px; padding: 14px;
            min-height: 200px; max-height: 500px; overflow-y: auto;
            margin-bottom: 14px; background: #fafafa; }
    .msg { margin: 10px 0; padding: 10px 14px; border-radius: 8px;
           white-space: pre-wrap; }
    .user { background: #e3f2fd; margin-left: 15%; }
    .assistant { background: #fff; border: 1px solid #eee; }
    .meta { font-size: 0.85em; color: #666; margin-top: 6px;
            border-top: 1px dashed #ddd; padding-top: 6px; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 4px;
             font-weight: 600; margin-right: 6px; font-size: 0.8em; }
    .b-local { background: #c8e6c9; color: #2e7d32; }
    .b-cloud { background: #bbdefb; color: #1565c0; }
    .b-offline { background: #ffcdd2; color: #b71c1c; }
    #form { display: flex; gap: 8px; }
    #q { flex: 1; padding: 10px; border-radius: 8px; border: 1px solid #ddd; }
    button { padding: 10px 18px; border-radius: 8px; border: none;
             background: #007bff; color: #fff; cursor: pointer; }
    button:disabled { background: #ccc; }
    #toggle { background: #6c757d; margin-left: 8px; }
  </style>
</head>
<body>
  <h1>Hybrid Local + Cloud</h1>
  <div id="status" class="online">🟢 Online — local + cloud available</div>
  <div id="chat"></div>
  <form id="form">
    <input id="q" type="text" placeholder="Спросите что-нибудь..." autocomplete="off" />
    <button id="send" type="submit">→</button>
    <button id="toggle" type="button" title="Toggle offline (for test)">⏻</button>
  </form>

  <script>
    const chat = document.getElementById('chat');
    const form = document.getElementById('form');
    const qInput = document.getElementById('q');
    const sendBtn = document.getElementById('send');
    const toggleBtn = document.getElementById('toggle');
    const statusDiv = document.getElementById('status');
    let isOffline = false;

    function refreshStatus() {
      statusDiv.className = isOffline ? 'offline' : 'online';
      statusDiv.textContent = isOffline
        ? '🔴 Offline — local only'
        : '🟢 Online — local + cloud available';
    }

    toggleBtn.addEventListener('click', async () => {
      isOffline = !isOffline;
      await fetch('/admin/offline?offline=' + isOffline, {method: 'POST'});
      refreshStatus();
    });

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const q = qInput.value.trim();
      if (!q) return;
      qInput.value = '';
      sendBtn.disabled = true;

      const userDiv = document.createElement('div');
      userDiv.className = 'msg user';
      userDiv.textContent = q;
      chat.appendChild(userDiv);
      chat.scrollTop = chat.scrollHeight;

      try {
        const resp = await fetch('/ask', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({q}),
        });
        const data = await resp.json();
        const r = data.response || {};
        const answer = r.answer || r.error || '(нет ответа)';

        const div = document.createElement('div');
        div.className = 'msg assistant';

        const route = data.route_actual || '?';
        let badge;
        if (route.startsWith('cloud')) badge = '<span class="badge b-cloud">☁️ CLOUD</span>';
        else if (route.includes('privacy guard')) badge = '<span class="badge b-offline">🛡 PRIVACY</span>';
        else if (route.startsWith('local (offline')) badge = '<span class="badge b-offline">🔴 OFFLINE</span>';
        else badge = '<span class="badge b-local">🟢 LOCAL</span>';

        let meta = `route: <b>${route}</b>`;
        meta += ` · model: <code>${data.model_used || '?'}</code>`;
        meta += ` · reason: ${data.reason || '—'}`;
        meta += ` · wall: ${r.wall_s || '?'}s`;
        if (r.cost_usd !== undefined) meta += ` · cost: $${r.cost_usd}`;
        if (data.data_stayed_local) meta += ` · 📍 data stayed local`;

        div.innerHTML = `${badge}${answer}<div class="meta">${meta}</div>`;
        chat.appendChild(div);
        chat.scrollTop = chat.scrollHeight;
      } catch (e) {
        const div = document.createElement('div');
        div.className = 'msg assistant';
        div.textContent = 'ERROR: ' + e.message;
        chat.appendChild(div);
      } finally {
        sendBtn.disabled = false;
      }
    });
  </script>
</body>
</html>
"""


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)