# rag_variants.py
"""Variant runner for Day 29: one (model, ctx, template) combo on 10 questions."""
import json
import re
import subprocess
import time
import urllib.error
import urllib.request

from embeddings_local import embed_one
from index_builder import load_index, search

OLLAMA_URL = "http://localhost:11434"
FENCE = "`" * 3


PROMPT_PLAIN = """Ответь на вопрос, опираясь на контекст. Дай краткий ответ (1-3 предложения).

КОНТЕКСТ:
{context}

ВОПРОС: {question}
"""

PROMPT_JSON = """Ответь на вопрос по контексту. Верни ТОЛЬКО JSON (без markdown, без текста вне JSON):
{{"answer": "ответ по контексту", "confidence": "high"|"medium"|"low"|"unknown"}}

Если в контексте нет ответа — {{"answer": "В контексте нет ответа", "confidence": "unknown"}}

КОНТЕКСТ:
{context}

ВОПРОС: {question}
"""

PROMPT_COT = """Проанализируй вопрос, потом ответь.

КОНТЕКСТ:
{context}

ВОПРОС: {question}

Верни ТОЛЬКО JSON (без markdown):
{{"reasoning": "2-3 шага рассуждения", "answer": "итоговый ответ по контексту", "confidence": "high"|"medium"|"low"|"unknown"}}

Если в контексте нет ответа — confidence="unknown", answer="В контексте нет ответа".
"""

PROMPT_FEWSHOT = """Примеры:

Пример 1:
Контекст: [1] Функция add возвращает сумму двух чисел.
Вопрос: Что делает функция add?
Ответ: {{"answer": "Возвращает сумму двух чисел", "confidence": "high"}}

Пример 2:
Контекст: [1] Транспорт stdio использует stdin/stdout.
Вопрос: Какой транспорт использует stdin/stdout?
Ответ: {{"answer": "stdio", "confidence": "high"}}

Теперь реальный вопрос.

КОНТЕКСТ:
{context}

ВОПРОС: {question}

Верни ТОЛЬКО JSON: {{"answer": "...", "confidence": "high"|"medium"|"low"|"unknown"}}
"""


def build_prompt(question, context, template):
    if template == "plain":
        return PROMPT_PLAIN.format(context=context, question=question)
    if template == "json":
        return PROMPT_JSON.format(context=context, question=question)
    if template == "cot":
        return PROMPT_COT.format(context=context, question=question)
    if template == "fewshot":
        return PROMPT_FEWSHOT.format(context=context, question=question)
    raise ValueError(f"unknown template: {template}")


def _extract_json(raw):
    raw = raw.strip()
    if raw.startswith(FENCE):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    if not raw.startswith("{"):
        first = raw.find("{")
        last = raw.rfind("}")
        if first != -1 and last != -1 and last > first:
            raw = raw[first:last + 1]
    return json.loads(raw)


def parse_answer(raw, template):
    if template == "plain":
        return {"answer": raw.strip(), "confidence": "", "json_ok": True}
    try:
        data = _extract_json(raw)
        return {
            "answer": data.get("answer", ""),
            "confidence": data.get("confidence", ""),
            "reasoning": data.get("reasoning", ""),
            "json_ok": True,
        }
    except Exception as e:
        return {"answer": raw.strip(), "confidence": "",
                "json_ok": False, "json_error": str(e)[:100]}


def ollama_ram_mb():
    ps = ("Get-Process | Where-Object {$_.ProcessName -match "
          "'ollama|llama|runner'} | Measure-Object WorkingSet64 -Sum "
          "| Select-Object -ExpandProperty Sum")
    try:
        out = subprocess.check_output(
            ["powershell", "-NoProfile", "-Command", ps], text=True
        ).strip()
        return round(int(out) / 1024 / 1024, 1) if out else 0.0
    except Exception:
        return None


def ollama_stop(model):
    try:
        subprocess.run(["ollama", "stop", model], capture_output=True, timeout=120)
        time.sleep(2)
    except Exception:
        pass


def stream_generate(model, prompt, num_ctx):
    """Стриминг через /api/generate. Меряет TTFT, tok/s, load."""
    body = {"model": model, "prompt": prompt, "stream": True, "think": False}
    if num_ctx:
        body["options"] = {"num_ctx": num_ctx}

    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )

    t0 = time.time()
    t_first = None
    text = ""
    stats = {}

    try:
        with urllib.request.urlopen(req, timeout=600) as resp:
            for line in resp:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line.decode("utf-8"))
                except json.JSONDecodeError:
                    continue
                if data.get("response"):
                    if t_first is None:
                        t_first = time.time() - t0
                    text += data["response"]
                if data.get("done"):
                    stats = {
                        "eval_count": data.get("eval_count", 0),
                        "eval_duration_ns": data.get("eval_duration", 0),
                        "load_duration_ns": data.get("load_duration", 0),
                        "prompt_eval_duration_ns": data.get("prompt_eval_duration", 0),
                    }
                    break
    except urllib.error.HTTPError as e:
        return {"error": f"HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')[:200]}",
                "text": text, "ttft_s": None, "wall_s": round(time.time() - t0, 2)}
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}",
                "text": text, "ttft_s": None, "wall_s": round(time.time() - t0, 2)}

    wall = time.time() - t0
    ec = stats.get("eval_count", 0)
    ed_ns = stats.get("eval_duration_ns", 0)
    tok_s = ec / (ed_ns / 1e9) if ed_ns else 0

    return {
        "text": text,
        "ttft_s": round(t_first, 2) if t_first else round(wall, 2),
        "wall_s": round(wall, 2),
        "eval_count": ec,
        "tok_s": round(tok_s, 2),
        "load_s": round(stats.get("load_duration_ns", 0) / 1e9, 2),
        "prompt_eval_s": round(stats.get("prompt_eval_duration_ns", 0) / 1e9, 2),
    }


def run_question(index_data, model, ctx, template, question):
    chunks, matrix, _ = index_data
    q_vec = embed_one(question)
    hits = search(q_vec, matrix, chunks, top_k=3)
    context = "\n\n".join(
        f"[{i}] source={c.get('source','?')} section={c.get('section','—')}\n{c['text']}"
        for i, (_, c) in enumerate(hits, 1)
    )
    prompt = build_prompt(question, context, template)
    r = stream_generate(model, prompt, ctx)
    if "error" in r:
        return {"error": r["error"]}
    parsed = parse_answer(r["text"], template)
    return {
        "answer": parsed.get("answer", ""),
        "confidence": parsed.get("confidence", ""),
        "json_ok": parsed.get("json_ok", True),
        "ttft_s": r["ttft_s"],
        "wall_s": r["wall_s"],
        "tok_s": r["tok_s"],
        "load_s": r["load_s"],
        "prompt_eval_s": r["prompt_eval_s"],
        "eval_count": r["eval_count"],
        "ram_mb": ollama_ram_mb(),
        "hits_sources": [src for _, src, _ in
                         [(s, c.get("source"), "") for s, c in hits]],
    }