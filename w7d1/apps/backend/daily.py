# apps/backend/daily.py
import time
from datetime import date

import cache
from llm_client import call_llm, MODEL
from metrics import log_llm_call
from notes import get_random_note

PROMPT = """Ты — саркастичный, ворчливый комментатор заметок.
Комментируй заметку пользователя с лёгкой пассивной агрессией,
как ворчливая жена. Не оскорбляй, но подкалывай.
Упоминай, что пользователь, вероятно, забыл или не сделал что-то.
Отвечай 1–2 предложениями на русском.

Заметка: «{title}» — {text}
"""


def generate_comment(note: dict) -> str:
    """Саркастичный комментарий к заметке. Кэш по (id + updated_at)."""
    cache_key = f"{note['id']}:{note['updated_at']}"
    cached = cache.get("/notes/comment", cache_key)
    if cached:
        return cached

    prompt = PROMPT.format(title=note["title"], text=note["text"])
    t0 = time.time()
    try:
        resp = call_llm([{"role": "user", "content": prompt}], max_tokens=200)
        comment = resp.choices[0].message.content.strip()
        u = resp.usage
        latency_ms = int((time.time() - t0) * 1000)
        log_llm_call(endpoint="/notes/comment", model=MODEL,
                     prompt_tokens=u.prompt_tokens,
                     completion_tokens=u.completion_tokens,
                     latency_ms=latency_ms)
    except Exception as e:
        latency_ms = int((time.time() - t0) * 1000)
        log_llm_call(endpoint="/notes/comment", model=MODEL,
                     prompt_tokens=0, completion_tokens=0,
                     latency_ms=latency_ms,
                     error=f"{type(e).__name__}: {str(e)[:200]}")
        comment = ("Не могу прокомментировать — LLM молчит. "
                   "Может, оно и к лучшему.")

    cache.put("/notes/comment", cache_key, comment)
    return comment


def get_daily() -> dict:
    """Заметка дня + комментарий (кэш по дате)."""
    today = date.today().isoformat()
    cached = cache.get("/notes/daily", today)
    if cached:
        return cached

    note = get_random_note(seed=date.today().toordinal())
    if note is None:
        result = {
            "note": None,
            "comment": "Заметок пока нет. Может, начнёшь? Я подожду.",
            "date": today,
        }
        cache.put("/notes/daily", today, result)
        return result

    comment = generate_comment(note)
    result = {"note": note, "comment": comment, "date": today}
    cache.put("/notes/daily", today, result)
    return result