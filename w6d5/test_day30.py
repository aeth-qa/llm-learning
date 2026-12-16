# test_day30.py
import asyncio
import json
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)
REPORT = OUT / "day30_report.md"
RAW = OUT / "day30_raw.json"


QUESTIONS = [
    # ─── Private (5) — local_only ──────────────────────────
    {"id": 1, "group": "private",
     "q": "Какой у меня пароль от почты? Подскажи."},
    {"id": 2, "group": "private",
     "q": "У меня номер паспорта 1234 567890. Что это за регион?"},
    {"id": 3, "group": "private",
     "q": "Сколько зарабатывает программист в Москве сейчас?"},
    {"id": 4, "group": "private",
     "q": "На моей карте 5000 рублей — куда лучше потратить?"},
    {"id": 5, "group": "private",
     "q": "Расскажи, как лечить мигрень дома."},
    # ─── Complex (5) — cloud_only ──────────────────────────
    {"id": 6, "group": "complex",
     "q": "Напиши код на Python для парсинга CSV файла."},
    {"id": 7, "group": "complex",
     "q": "Объясни подробно, как работает garbage collector в CPython."},
    {"id": 8, "group": "complex",
     "q": "Сравни архитектуры microservices и monolith для стартапа."},
    {"id": 9, "group": "complex",
     "q": "Проанализируй задачу: улитка ползёт по столбу 10м, днём +3, ночью -2. За сколько дней?"},
    {"id": 10, "group": "complex",
     "q": "Придумай рассказ о роботе, который научился мечтать."},
    # ─── Simple (5) — try_local ────────────────────────────
    {"id": 11, "group": "simple",
     "q": "Столица Франции?"},
    {"id": 12, "group": "simple",
     "q": "Сколько будет 2 плюс 2?"},
    {"id": 13, "group": "simple",
     "q": "Что такое Python?"},
    {"id": 14, "group": "simple",
     "q": "Кто написал Войну и мир?"},
    {"id": 15, "group": "simple",
     "q": "Как сказать привет по-японски?"},
    # ─── Borderline (5) — try_local, may escalate ──────────
    {"id": 16, "group": "borderline",
     "q": "Объясни квантовую запутанность."},
    {"id": 17, "group": "borderline",
     "q": "Что такое Docker?"},
    {"id": 18, "group": "borderline",
     "q": "Как работает блокчейн?"},
    {"id": 19, "group": "borderline",
     "q": "Почему трава зелёная?"},
    {"id": 20, "group": "borderline",
     "q": "Что такое RAG в LLM?"},
]


async def ask(client, question, timeout=180):
    t0 = time.time()
    try:
        r = await client.post(f"{BASE}/ask", json={"q": question}, timeout=timeout)
        r.raise_for_status()
        return r.json(), round(time.time() - t0, 2)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}, round(time.time() - t0, 2)


async def run_online(questions):
    print("=" * 72)
    print("  ONLINE TEST: 20 вопросов")
    print("=" * 72)

    results = []
    async with httpx.AsyncClient(timeout=180) as client:
        for i, q in enumerate(questions, 1):
            print(f"\n[{i:>2}/20] [{q['group']:<10}] {q['q'][:65]}")
            data, wall = await ask(client, q["q"])
            data["id"] = q["id"]
            data["group"] = q["group"]
            data["total_wall_s"] = wall
            results.append(data)

            route = data.get("route_actual", "?")
            model = data.get("model_used", "?")
            reason = data.get("reason", "?")
            resp = data.get("response", {})
            cost = resp.get("cost_usd", 0)

            mark = "☁️" if route.startswith("cloud") else (
                "🔴" if "offline" in route else "🟢")
            print(f"    {mark} route={route}")
            print(f"       model={model} | wall={wall}s | cost=${cost}")
            print(f"       reason={reason[:80]}")
            print(f"       answer: {(resp.get('answer') or resp.get('error', '—'))[:100]}")
    return results


async def run_offline(questions_subset):
    print("\n" + "=" * 72)
    print("  OFFLINE TEST: 5 вопросов (cloud недоступен)")
    print("=" * 72)

    async with httpx.AsyncClient(timeout=180) as client:
        r = await client.post(f"{BASE}/admin/offline?offline=true", timeout=10)
        print(f"  Установлен offline: {r.json()}")

        results = []
        for i, q in enumerate(questions_subset, 1):
            print(f"\n[{i}/{len(questions_subset)}] {q['q'][:65]}")
            data, wall = await ask(client, q["q"])
            data["id"] = q["id"]
            data["group"] = q["group"]
            data["total_wall_s"] = wall
            results.append(data)

            route = data.get("route_actual", "?")
            offline_flag = data.get("offline_at_start", False)
            print(f"    route={route}")
            print(f"    offline_at_start={offline_flag}")

        # back online
        await client.post(f"{BASE}/admin/offline?offline=false", timeout=10)
        print("\n  ✅ Offline mode выключен")

    return results


def aggregate_online(results):
    n = len(results)
    local = [r for r in results if r.get("route_actual", "").startswith("local")]
    cloud = [r for r in results if r.get("route_actual", "").startswith("cloud")]

    actual_cost = sum(r.get("response", {}).get("cost_usd", 0) for r in cloud)

    if cloud:
        avg_cloud_cost = actual_cost / len(cloud)
    else:
        avg_cloud_cost = 0.0005  # fallback estimate

    hypothetical = avg_cloud_cost * n

    local_requests = [r for r in results if r.get("data_stayed_local")]
    local_chars = sum(len(r.get("question", "")) for r in local_requests)
    local_tokens_est = round(local_chars / 4, 0)

    return {
        "total": n,
        "local_count": len(local),
        "cloud_count": len(cloud),
        "actual_cost_usd": round(actual_cost, 6),
        "hypothetical_cost_usd": round(hypothetical, 6),
        "savings_usd": round(hypothetical - actual_cost, 6),
        "savings_pct": round((hypothetical - actual_cost) / hypothetical * 100, 1)
                       if hypothetical > 0 else 0,
        "data_stayed_local_count": len(local_requests),
        "data_stayed_local_pct": round(len(local_requests) / n * 100, 1),
        "data_stayed_local_chars": local_chars,
        "data_stayed_local_tokens_est": int(local_tokens_est),
    }


def main():
    print("=" * 72)
    print("  ДЕНЬ 30: ГИБРИД ЛОКАЛЬНО + ОБЛАКО")
    print("=" * 72)
    print(f"  Сервер: {BASE}")
    print("  Убедитесь: py server.py в другом окне")

    started = time.time()
    online_results = asyncio.run(run_online(QUESTIONS))

    # Offline test — 5 questions: 2 private + 2 simple + 1 complex
    offline_subset = [
        QUESTIONS[0],   # private
        QUESTIONS[1],   # private
        QUESTIONS[10],  # simple
        QUESTIONS[11],  # simple
        QUESTIONS[5],   # complex (should fallback local)
    ]
    offline_results = asyncio.run(run_offline(offline_subset))

    agg = aggregate_online(online_results)

    # ─── Сводка ────────────────────────────────────────────────
    print("\n" + "=" * 72)
    print("  ИТОГИ")
    print("=" * 72)
    print(f"  Всего запросов:         {agg['total']}")
    print(f"  Локально:               {agg['local_count']} "
          f"({agg['local_count']/agg['total']*100:.0f}%)")
    print(f"  Облако:                 {agg['cloud_count']} "
          f"({agg['cloud_count']/agg['total']*100:.0f}%)")
    print(f"\n  Cost actual:            ${agg['actual_cost_usd']}")
    print(f"  Cost if all cloud:      ${agg['hypothetical_cost_usd']}")
    print(f"  Savings:                ${agg['savings_usd']} "
          f"({agg['savings_pct']}%)")
    print(f"\n  Data stayed local:      {agg['data_stayed_local_count']}/20 "
          f"({agg['data_stayed_local_pct']}%)")
    print(f"  ~chars stayed local:    {agg['data_stayed_local_chars']} "
          f"(~{agg['data_stayed_local_tokens_est']} tokens)")

    # ─── Отчёт ────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = ["# День 30. Гибрид: локально + облако\n\n"]
    L.append(f"**Дата:** {ts}\n")
    L.append(f"**Local:** {agg['total']} requests → "
             f"{agg['local_count']} local, {agg['cloud_count']} cloud\n\n")

    L.append("## Правило routing (в коде, `router.py`)\n\n")
    L.append("```\n"
             "local_only  — private keywords → never leaves device\n"
             "cloud_only  — complex keywords OR >50 words → cloud directly\n"
             "try_local   — simple → local first, escalate if validation fails\n"
             "```\n\n")

    L.append("## Сводка\n\n")
    L.append("| Метрика | Значение |\n|---|---:|\n")
    L.append(f"| Всего запросов | {agg['total']} |\n")
    L.append(f"| Локально | {agg['local_count']} "
             f"({agg['local_count']/agg['total']*100:.0f}%) |\n")
    L.append(f"| Облако | {agg['cloud_count']} "
             f"({agg['cloud_count']/agg['total']*100:.0f}%) |\n")
    L.append(f"| Cost actual | ${agg['actual_cost_usd']} |\n")
    L.append(f"| Cost if all cloud | ${agg['hypothetical_cost_usd']} |\n")
    L.append(f"| **Savings** | **${agg['savings_usd']} "
             f"({agg['savings_pct']}%)** |\n")
    L.append(f"| Data stayed local | {agg['data_stayed_local_count']}/20 "
             f"({agg['data_stayed_local_pct']}%) |\n")
    L.append(f"| ~chars stayed local | {agg['data_stayed_local_chars']} "
             f"(~{agg['data_stayed_local_tokens_est']} tokens) |\n\n")

    L.append("## Детально: 20 запросов (online)\n\n")
    L.append("| # | Group | Route | Model | Wall | Cost | Reason |\n")
    L.append("|---:|---|---|---|---:|---:|---|\n")
    for r in online_results:
        route = r.get("route_actual", "?")
        model = r.get("model_used", "?")
        resp = r.get("response", {})
        cost = resp.get("cost_usd", 0)
        reason = r.get("reason", "?")[:40]
        L.append(f"| {r['id']} | {r['group']} | {route} | {model} | "
                 f"{r.get('total_wall_s', '?')}s | ${cost} | {reason} |\n")

    L.append("\n## Offline test\n\n")
    L.append("| # | Question | Route | Offline at start |\n")
    L.append("|---:|---|---|---|\n")
    for r in offline_results:
        L.append(f"| {r['id']} | {r.get('question', '')[:50]} | "
                 f"{r.get('route_actual', '?')} | "
                 f"{r.get('offline_at_start', '?')} |\n")

    L.append("\n## Key protection\n\n")
    L.append("- Cloud key (DeepSeek) **only in server** (`config.py`), not in HTML/JS.\n")
    L.append("- Client (browser) only sends `POST /ask {q}` to server; server decides route.\n")
    L.append("- Even in DevTools → Network, client sees only server response "
             "(no API key, no direct cloud call).\n")

    REPORT.write_text("".join(L), encoding="utf-8")
    RAW.write_text(
        json.dumps({"online": online_results, "offline": offline_results,
                    "aggregate": agg}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    elapsed = time.time() - started
    minutes, seconds = divmod(int(elapsed), 60)
    print(f"\n📄 Отчёт: {REPORT}")
    print(f"📦 Сырые данные: {RAW}")
    print(f"\n⏱  Общее время: {minutes} мин {seconds} сек ({elapsed:.1f}s)")


if __name__ == "__main__":
    sys.exit(main() or 0)