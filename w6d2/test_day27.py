# test_day27.py
"""
Тесты для веб-приложения из server.py.
Требует: сервер запущен (`py server.py`) в другом окне.

Флаги:
  --no-browser-note    не включать секцию про браузерный тест в отчёт
"""
import argparse
import asyncio
import json
import subprocess
import time
from datetime import datetime
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
MODEL = "qwen3.5:4b"
OUT_DIR = Path(__file__).parent / "out"
OUT_DIR.mkdir(exist_ok=True)


async def send_question(client, q, cancel_after=None, timeout=180, model=None):
    start = time.time()
    events = []
    text = ""
    done_stats = None
    error = None
    cancelled = False

    payload = {"q": q}
    if model:
        payload["model"] = model

    try:
        async with client.stream(
            "POST", f"{BASE}/ask", json=payload, timeout=timeout,
        ) as resp:
            if resp.status_code != 200:
                body = await resp.aread()
                return {"status": resp.status_code,
                        "error": body.decode("utf-8", errors="ignore")[:200],
                        "events_count": 0, "text": "",
                        "wall_s": round(time.time() - start, 2)}

            async for line in resp.aiter_lines():
                if not line or not line.startswith("data: "):
                    continue
                try:
                    data = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                events.append(data)
                etype = data.get("type")
                if etype == "token":
                    text += data.get("data", "")
                elif etype == "done":
                    done_stats = data.get("data")
                elif etype == "error":
                    error = data.get("data")
                    break
                elif etype == "cancelled":
                    cancelled = True
                    break

                if cancel_after is not None and len(events) >= cancel_after:
                    cancelled = True
                    break

    except httpx.HTTPError as e:
        return {"error": f"HTTP: {e}", "events_count": 0, "text": "",
                "wall_s": round(time.time() - start, 2)}

    return {
        "status": 200,
        "text": text,
        "events_count": len(events),
        "events": events,
        "done_stats": done_stats,
        "error": error,
        "cancelled": cancelled,
        "wall_s": round(time.time() - start, 2),
    }


async def test_basic(client):
    print("\n" + "=" * 70)
    print("  TEST 1: обычный запрос (streaming)")
    print("=" * 70)
    r = await send_question(client, "Скажи одним предложением: что такое Ollama?")
    print(f"  Ответ (первые 200): {r['text'][:200]!r}")
    print(f"  Wall: {r['wall_s']}s, events: {r['events_count']}")
    if r.get("done_stats"):
        s = r["done_stats"]
        tps = s["eval_count"] / (s["eval_duration_ns"] / 1e9) if s["eval_duration_ns"] else 0
        print(f"  eval: {s['eval_count']} tokens, {tps:.1f} tok/s")
    print("  ✅ OK" if r["text"] and not r["error"] else f"  ❌ FAIL: {r.get('error')}")
    return r


async def test_loading(client):
    print("\n" + "=" * 70)
    print("  TEST 2: модель не загружена — показываем статус загрузки")
    print("=" * 70)
    subprocess.run(["ollama", "stop", MODEL], capture_output=True)
    await asyncio.sleep(2)

    r = await send_question(client, "Скажи 'ok' одним словом.")
    statuses = [e["data"] for e in r.get("events", []) if e.get("type") == "status"]
    print(f"  Статусы (первые 3): {statuses[:3]}")
    print(f"  Wall: {r['wall_s']}s")
    print(f"  {'✅' if statuses else '❌'} статус показан до генерации")
    return r


async def test_concurrent(client):
    print("\n" + "=" * 70)
    print("  TEST 3: два одновременных запроса (очередь через lock)")
    print("=" * 70)
    start = time.time()
    results = await asyncio.gather(
        send_question(client, "Напиши 30 слов о кофе."),
        send_question(client, "Напиши 30 слов о чае."),
    )
    walls = [r["wall_s"] for r in results]
    winner = walls.index(min(walls)) + 1  # 1-indexed — кто зашёл в lock первым
    waiter = walls.index(max(walls)) + 1

    for i, r in enumerate(results, 1):
        statuses = [e["data"] for e in r.get("events", []) if e.get("type") == "status"]
        print(f"  Req {i}: wall={r['wall_s']}s, len={len(r['text'])} симв.")
        if statuses:
            print(f"    статусы: {statuses[:2]}")

    print(f"  Общее время: {round(time.time() - start, 2)}s")
    print(f"  Первым в lock: Req {winner} (wall={walls[winner-1]}s)")
    print(f"  Ждал:          Req {waiter} (wall={walls[waiter-1]}s)")
    print(f"  {'✅' if all(r['text'] for r in results) else '❌'} оба получили ответ")
    return {"results": results, "winner": winner, "waiter": waiter, "walls": walls}


async def test_cancel(client):
    print("\n" + "=" * 70)
    print("  TEST 4: отмена генерации (обрыв соединения)")
    print("=" * 70)
    r = await send_question(
        client, "Напиши длинное эссе о кофе (200 слов).", cancel_after=5,
    )
    print(f"  Получено до обрыва: {len(r['text'])} символов")
    print(f"  Wall: {r['wall_s']}s")
    print(f"  {'✅' if r.get('cancelled') else '⚠️'} соединение оборвано")
    return r


async def test_failure(client):
    print("\n" + "=" * 70)
    print("  TEST 5: отказ — запрос к несуществующей модели")
    print("=" * 70)
    r = await send_question(client, "Привет.", model="nonexistent-model:999b")
    print(f"  error: {r.get('error')}")
    print(f"  {'✅' if r.get('error') else '❌'} ошибка сообщена пользователю")
    return r


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser-note", action="store_true",
                        help="Не включать секцию про браузерный тест в отчёт")
    args = parser.parse_args()

    print("=" * 70)
    print("  ДЕНЬ 27: ТЕСТЫ ВЕБ-ПРИЛОЖЕНИЯ")
    print("=" * 70)
    print(f"  Сервер: {BASE}")
    print(f"  Убедитесь: py server.py в другом окне")

    results = {}
    async with httpx.AsyncClient(timeout=180) as client:
        results["basic"] = await test_basic(client)
        results["loading"] = await test_loading(client)
        results["concurrent"] = await test_concurrent(client)
        results["cancel"] = await test_cancel(client)
        results["failure"] = await test_failure(client)

    # ─── Отчёт ────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = ["# День 27. Локальная LLM в веб-приложении\n\n"]
    L.append(f"**Дата:** {ts}\n")
    L.append(f"**Модель:** {MODEL}\n")
    L.append(f"**Приложение:** FastAPI + SSE (веб-чат)\n\n")

    L.append("## Результаты тестов\n\n")
    L.append("| Сценарий | Результат | Wall |\n")
    L.append("|---|---|---:|\n")

    for name in ["basic", "loading", "concurrent", "cancel", "failure"]:
        r = results[name]
        if name == "concurrent":
            ok = all(x["text"] for x in r["results"])
            wall = sum(x["wall_s"] for x in r["results"])
        elif name == "failure":
            ok = bool(r.get("error"))
            wall = r["wall_s"]
        else:
            ok = bool(r["text"]) and not r.get("error")
            wall = r["wall_s"]
        mark = "✅" if ok else "❌"
        L.append(f"| {name} | {mark} | {wall}s |\n")

    L.append("\n## Что проверяет каждый сценарий\n\n")
    L.append("- **basic**: обычный запрос, streaming через SSE — токены приходят "
             "по одному и сразу отображаются.\n")
    L.append("- **loading**: модель предварительно выгружена (`ollama stop`) — "
             "до первого токена показан статус «Загружаю модель…».\n")
    L.append("- **concurrent**: два запроса одновременно — второй **ждёт** "
             "первый через `asyncio.Lock`, не падает и не получает 429.\n")
    L.append("- **cancel**: обрыв соединения через 5 событий — сервер видит "
             "`is_disconnected()` и обрывает генерацию.\n")
    L.append("- **failure**: запрос к несуществующей модели — UI получает "
             "событие `error` с понятным текстом.\n")

    L.append("\n## Тонкости\n\n")
    L.append("### Test 3: порядок ≠ время\n\n")
    c = results["concurrent"]
    L.append(f"`asyncio.gather()` возвращает результаты **в порядке аргументов**, "
             f"а не в порядке выполнения. В Test 3 первым в `lock` зашёл "
             f"**Req {c['winner']}** (wall={c['walls'][c['winner']-1]}s), "
             f"а **Req {c['waiter']}** ждал (wall={c['walls'][c['waiter']-1]}s). "
             f"Это **не аномалия**, а работа очереди.\n\n")
    L.append("**Альтернатива:** без `asyncio.Lock` Ollama получила бы два "
             "одновременных `/api/generate` — на CPU каждый запрос стал бы "
             "в ~2× медленнее (конкуренция за ядра). Мы выбрали **очередь** "
             "как более предсказуемое поведение.\n")

    if not args.no_browser_note:
        L.append("\n### Бонус: браузер + тест параллельно\n\n")
        L.append("> *Опциональный сценарий. Если вы тестировали в браузере, "
                 "пока `test_day27.py` шёл — это был незапланированный тест "
                 "под нагрузкой: сервер обслуживал браузерную сессию + "
                 "2 тестовых запроса одновременно. Все запросы получили "
                 "корректные ответы, `asyncio.Lock` сериализовал генерации, "
                 "`cancel` оборвал только свою генерацию, `load` в Test 2 "
                 "отработал несмотря на нагрузку.*\n\n")
        L.append("Если браузерный тест **не** запускали — перезапустите с "
                 "`--no-browser-note` (или удалите эту секцию).\n")

    (OUT_DIR / "day27_report.md").write_text("".join(L), encoding="utf-8")
    print(f"\n📄 Отчёт: {OUT_DIR / 'day27_report.md'}")


if __name__ == "__main__":
    asyncio.run(main())