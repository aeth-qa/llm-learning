# apps/backend/observer.py
import json
import os
from datetime import datetime, timezone

from openai import OpenAI
from metrics import get_summary

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
MODEL = "deepseek-chat"

OBSERVER_PROMPT = """Ты — наблюдатель (observer) сервиса заметок.
Ты получаешь метрики запросов к LLM за период и отвечаешь на вопросы о состоянии сервиса.

ПРАВИЛА:
1. Опирайся ТОЛЬКО на данные в METRICS. Не выдумывай цифры.
2. Если чего-то нет в данных — так и скажи.
3. Будь краток и по делу.
4. Если видишь проблему (высокий error_rate, дорогие запросы, медленные вызовы) — укажи её.

METRICS (JSON):
{metrics}
"""


def _ask_llm(metrics: dict, question: str) -> str:
    payload = json.dumps(metrics, ensure_ascii=False)[:8000]
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": OBSERVER_PROMPT.format(metrics=payload)},
            {"role": "user", "content": question},
        ],
        temperature=0.0,
        max_tokens=1000,
    )
    return (resp.choices[0].message.content or "").strip()


def observer_ask(question: str, since: str | None = None) -> dict:
    metrics = get_summary(since=since)
    return {"answer": _ask_llm(metrics, question), "since": since}


def observer_report(since: str | None = None) -> dict:
    metrics = get_summary(since=since)
    q = ("Сделай сводку состояния сервиса: сколько было запросов, общая стоимость, "
         "средняя задержка, доля ошибок, самые дорогие и самые медленные запросы, "
         "какие инструменты вызывались. Укажи проблемы, если есть.")
    return {"report": _ask_llm(metrics, q), "metrics": metrics}


def check_alerts() -> list[dict]:
    err_thr = float(os.environ.get("ALERT_ERROR_RATE", "0.1"))
    budget = float(os.environ.get("ALERT_DAILY_BUDGET_USD", "1.0"))
    since = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    ).isoformat(timespec="seconds")
    m = get_summary(since=since)
    alerts = []
    er = m["total"]["error_rate"]
    if er > err_thr:
        alerts.append({"type": "error_rate", "value": er, "threshold": err_thr})
    cost = m["total"]["cost_usd"]
    if cost > budget:
        alerts.append({"type": "daily_budget", "value": cost, "threshold": budget})
    return alerts