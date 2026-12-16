# server.py
import asyncio
import json
import time

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel

OLLAMA_URL = "http://localhost:11434"
MODEL = "qwen3.5:4b"

app = FastAPI()
_lock = asyncio.Lock()  # одна генерация одновременно


class AskRequest(BaseModel):
    q: str
    model: str | None = None  # опционально — для теста отказа


def sse(event_type, data):
    return f"data: {json.dumps({'type': event_type, 'data': data}, ensure_ascii=False)}\n\n"


HTML = """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="utf-8">
  <title>Local LLM Chat</title>
  <style>
    body { font-family: system-ui; max-width: 800px; margin: 30px auto; padding: 20px; }
    h1 { font-size: 1.4em; }
    #chat { border: 1px solid #ddd; border-radius: 8px; padding: 16px;
            min-height: 300px; max-height: 600px; overflow-y: auto;
            margin-bottom: 16px; background: #fafafa; }
    .msg { margin: 8px 0; padding: 8px 12px; border-radius: 8px;
           white-space: pre-wrap; }
    .user { background: #e3f2fd; margin-left: 20%; }
    .assistant { background: #fff; border: 1px solid #eee; }
    .status { color: #888; font-style: italic; font-size: 0.9em; }
    .error { color: #c00; font-weight: bold; }
    #form { display: flex; gap: 8px; }
    #question { flex: 1; padding: 10px 14px; border-radius: 8px;
                border: 1px solid #ddd; font-size: 1em; }
    button { padding: 10px 20px; border-radius: 8px; border: none;
             background: #007bff; color: white; cursor: pointer; font-size: 1em; }
    button:hover { background: #0056b3; }
    button:disabled { background: #ccc; cursor: not-allowed; }
  </style>
</head>
<body>
  <h1>Локальный чат (qwen3.5:4b, Ollama)</h1>
  <div id="chat"></div>
  <form id="form">
    <input id="question" type="text" placeholder="Спросите что-нибудь..." autocomplete="off" />
    <button id="send" type="submit">Отправить</button>
  </form>

  <script>
    const chat = document.getElementById('chat');
    const form = document.getElementById('form');
    const question = document.getElementById('question');
    const sendBtn = document.getElementById('send');
    let currentAbort = null;

    function addMessage(role, text) {
      const div = document.createElement('div');
      div.className = 'msg ' + role;
      div.textContent = text;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
      return div;
    }
    function addStatus(text) {
      const div = document.createElement('div');
      div.className = 'msg status';
      div.textContent = text;
      chat.appendChild(div);
      chat.scrollTop = chat.scrollHeight;
      return div;
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      const q = question.value.trim();
      if (!q) return;

      if (currentAbort) currentAbort.abort();

      addMessage('user', q);
      question.value = '';
      sendBtn.disabled = true;

      const controller = new AbortController();
      currentAbort = controller;

      let assistantDiv = null;
      let statusDiv = null;
      let text = '';

      try {
        const resp = await fetch('/ask', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({q}),
          signal: controller.signal,
        });

        if (!resp.ok) {
          addMessage('assistant', 'Ошибка ' + resp.status + ': ' + (await resp.text()));
          return;
        }

        const reader = resp.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const {done, value} = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, {stream: true});

          const parts = buffer.split('\\n\\n');
          buffer = parts.pop();

          for (const part of parts) {
            if (!part.startsWith('data: ')) continue;
            const data = JSON.parse(part.slice(6));

            if (data.type === 'status') {
              if (statusDiv) statusDiv.textContent = data.data;
              else statusDiv = addStatus(data.data);
            } else if (data.type === 'token') {
              if (statusDiv) { statusDiv.remove(); statusDiv = null; }
              if (!assistantDiv) assistantDiv = addMessage('assistant', '');
              text += data.data;
              assistantDiv.textContent = text;
              chat.scrollTop = chat.scrollHeight;
            } else if (data.type === 'done') {
              if (statusDiv) { statusDiv.remove(); statusDiv = null; }
              const s = data.data;
              const toks = s.eval_count || 0;
              const tps = s.eval_duration_ns ? (toks / (s.eval_duration_ns / 1e9)).toFixed(1) : '?';
              addStatus(`Готово: ${toks} токенов, ${tps} tok/s, ${s.wall_s}с`);
            } else if (data.type === 'error') {
              if (statusDiv) { statusDiv.remove(); statusDiv = null; }
              if (!assistantDiv) assistantDiv = addMessage('assistant', '');
              assistantDiv.innerHTML = '<span class="error">Ошибка: ' + data.data + '</span>';
            } else if (data.type === 'cancelled') {
              if (statusDiv) { statusDiv.remove(); statusDiv = null; }
              addStatus('Генерация отменена');
            }
          }
        }
      } catch (e) {
        if (e.name !== 'AbortError') {
          addMessage('assistant', 'Ошибка сети: ' + e.message);
        }
      } finally {
        sendBtn.disabled = false;
        currentAbort = null;
      }
    });

    window.addEventListener('beforeunload', () => {
      if (currentAbort) currentAbort.abort();
    });
  </script>
</body>
</html>
"""


@app.get("/")
async def index():
    return HTMLResponse(HTML)


@app.post("/ask")
async def ask(request: Request, body: AskRequest):
    model = body.model or MODEL

    async def stream():
        # Проверка, что модель скачана
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                tags = await c.get(f"{OLLAMA_URL}/api/tags")
                available = [m.get("name", "") for m in tags.json().get("models", [])]
        except Exception as e:
            yield sse("error", f"Ollama недоступен: {type(e).__name__}: {e}")
            return

        if not any(model in a for a in available):
            yield sse("error", f"Модель '{model}' не установлена. Доступны: {available[:5]}")
            return

        # Проверка, загружена ли модель (для статуса «loading»)
        try:
            async with httpx.AsyncClient(timeout=5) as c:
                ps = await c.get(f"{OLLAMA_URL}/api/ps")
                loaded = [m.get("name", "") for m in ps.json().get("models", [])]
            if not any(model in l for l in loaded):
                yield sse("status", f"Загружаю модель {model} в память…")
        except Exception:
            pass

        # Очередь (если предыдущая генерация ещё идёт)
        if _lock.locked():
            yield sse("status", "Жду завершения предыдущей генерации…")

        async with _lock:
            try:
                started = time.time()
                async with httpx.AsyncClient(timeout=None) as client:
                    async with client.stream(
                        "POST",
                        f"{OLLAMA_URL}/api/generate",
                        json={
                            "model": model,
                            "prompt": body.q,
                            "stream": True,
                            "think": False,
                        },
                    ) as resp:
                        if resp.status_code != 200:
                            raw = await resp.aread()
                            yield sse("error",
                                      f"Ollama HTTP {resp.status_code}: "
                                      f"{raw.decode('utf-8', errors='ignore')[:200]}")
                            return

                        async for line in resp.aiter_lines():
                            if await request.is_disconnected():
                                yield sse("cancelled", "user disconnected")
                                return
                            if not line:
                                continue
                            try:
                                data = json.loads(line)
                            except json.JSONDecodeError:
                                continue

                            if data.get("response"):
                                yield sse("token", data["response"])

                            if data.get("done"):
                                yield sse("done", {
                                    "eval_count": data.get("eval_count", 0),
                                    "eval_duration_ns": data.get("eval_duration", 0),
                                    "load_duration_ns": data.get("load_duration", 0),
                                    "total_duration_ns": data.get("total_duration", 0),
                                    "wall_s": round(time.time() - started, 2),
                                })
                                return
            except httpx.HTTPError as e:
                yield sse("error", f"Ollama HTTP: {type(e).__name__}: {e}")
            except Exception as e:
                yield sse("error", f"{type(e).__name__}: {e}")

    return StreamingResponse(stream(), media_type="text/event-stream")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)