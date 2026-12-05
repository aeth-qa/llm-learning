# run_day22.py
import json
import sys
from pathlib import Path

from rag import RAG
from config import deepseek_client, DEEPSEEK_MODEL

BASE_DIR = Path(__file__).parent.resolve()
OUT_DIR = BASE_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)

FENCE = "`" * 3
TOP_K = 3

# ─── 10 контрольных вопросов ────────────────────────────────────────────
QUESTIONS = [
    {
        "id": 1,
        "question": "Что такое MCP и зачем он нужен?",
        "source": "01_concepts.md",
        "expected": "MCP (Model Context Protocol) — открытый стандарт, "
                    "позволяющий LLM-приложениям подключаться к внешним "
                    "источникам данных и инструментам через JSON-RPC. "
                    "Решает проблему дублирования адаптеров: сервер пишется "
                    "один раз и работает с любым клиентом.",
        "keywords": ["model context protocol", "mcp", "json-rpc", "стандарт", "адаптер"],
    },
    {
        "id": 2,
        "question": "Какие три примитива определяет протокол MCP?",
        "source": "01_concepts.md",
        "expected": "Tools (функции, вызываемые LLM), Resources (данные, "
                    "читаемые по URI), Prompts (шаблоны с аргументами).",
        "keywords": ["tools", "resources", "prompts", "инструмент", "ресурс", "промпт"],
    },
    {
        "id": 3,
        "question": "Как сравнить stdio и HTTP+SSE транспорты?",
        "source": "03_transports.md",
        "expected": "stdio — для локальных серверов, минимальная латентность, "
                    "без auth, single client, hard debugging. HTTP+SSE — для "
                    "удалённых, network latency, поддерживает auth (OAuth, "
                    "bearer), multi-client, easy debugging через curl.",
        "keywords": ["stdio", "http", "sse", "локальн", "удалён", "auth", "латентность"],
    },
    {
        "id": 4,
        "question": "Когда следует использовать stdio транспорт?",
        "source": "03_transports.md",
        "expected": "Когда сервер на той же машине, важна простота setup, "
                    "один пользователь, auth не требуется.",
        "keywords": ["локальн", "той же машине", "простота", "один пользователь", "без auth"],
    },
    {
        "id": 5,
        "question": "Как определить tool в Python SDK?",
        "source": "02_api.md",
        "expected": "Через декоратор @mcp.tool() над функцией с аннотациями "
                    "типов и docstring. SDK автоматически генерирует JSON Schema "
                    "из сигнатуры и Args.",
        "keywords": ["декоратор", "@mcp.tool", "аннотаци", "docstring", "json schema"],
    },
    {
        "id": 6,
        "question": "Что содержит ответ на запрос tools/list?",
        "source": "02_api.md",
        "expected": "Список tools, где для каждого указаны name, description "
                    "и inputSchema (JSON Schema параметров).",
        "keywords": ["name", "description", "inputschema", "список"],
    },
    {
        "id": 7,
        "question": "Какие шаги входят в initialize handshake?",
        "source": "04_lifecycle.md",
        "expected": "1) Клиент отправляет initialize с версией и capabilities. "
                    "2) Сервер валидирует и отвечает initialize result. "
                    "3) Клиент отправляет notifications/initialized. "
                    "4) Обе стороны переходят к работе.",
        "keywords": ["initialize", "notifications/initialized", "capabilit", "версия"],
    },
    {
        "id": 8,
        "question": "Что нужно делать клиенту при краше сервера?",
        "source": "04_lifecycle.md",
        "expected": "Обнаружить сбой, залогировать ошибку с in-flight запросом, "
                    "решить — retry с exponential backoff или fail, сбросить state "
                    "сессии (не предполагать, что сервер что-то помнит).",
        "keywords": ["detect", "log", "retry", "backoff", "reset", "сброс", "сбой"],
    },
    {
        "id": 9,
        "question": "Как защититься от path traversal в filesystem tool?",
        "source": "05_security.md",
        "expected": "Использовать safe_path: resolve путь, проверить через "
                    "is_relative_to(allowed_root), бросить ValueError если путь "
                    "выходит за пределы root.",
        "keywords": ["safe_path", "resolve", "is_relative_to", "path traversal", "allowed_root"],
    },
    {
        "id": 10,
        "question": "Сколько звёзд на GitHub у MCP Python SDK?",
        "source": None,   # ответа в базе нет
        "expected": "В документации нет информации о количестве звёзд на GitHub.",
        "keywords": ["нет информации", "нет данных", "не указано", "не содержится"],
        "should_refuse": True,
    },
]


# ─── LLM-судья ───────────────────────────────────────────────────────────
JUDGE_PROMPT = """Ты — строгий экзаменатор. Даны вопрос, эталонный ответ и ответ модели.
Определи, верно ли модель ответила на вопрос.

ВОПРОС: {question}
ЭТАЛОННЫЙ ОТВЕТ: {expected}
ОТВЕТ МОДЕЛИ: {answer}

Критерии:
- correct — ответ содержит все ключевые факты из эталона (формулировка может отличаться)
- partial — содержит часть фактов, но упускает важное
- incorrect — противоречит эталону, выдумывает, или отказывается отвечать там, где ответ есть

Верни ТОЛЬКО валидный JSON без markdown:
{{"verdict": "correct" | "partial" | "incorrect", "reason": "одно предложение"}}
"""


def judge(question, expected, answer):
    prompt = JUDGE_PROMPT.format(
        question=question, expected=expected, answer=answer[:1500],
    )
    try:
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=200,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith(FENCE):
            raw = raw.strip(FENCE).strip()
            if raw.lower().startswith("json"):
                raw = raw[4:].lstrip()
        data = json.loads(raw)
        return data.get("verdict", "incorrect"), data.get("reason", "")
    except Exception as e:
        return "incorrect", f"JUDGE_ERROR: {type(e).__name__}"


# ─── Проверка retrieval ──────────────────────────────────────────────────
def check_retrieval(hits, expected_source):
    """True, если нужный source попал в топ-K. Для вопросов без source — True."""
    if expected_source is None:
        return True
    sources = [c.get("source") for _, c in hits]
    return expected_source in sources


# ─── Один прогон по 10 вопросам ──────────────────────────────────────────
def run_mode(mode_name, rag=None):
    print(f"\n{'=' * 64}")
    print(f"  РЕЖИМ: {mode_name}")
    print(f"{'=' * 64}")

    results = []
    for q in QUESTIONS:
        print(f"\n[{q['id']}/10] {q['question'][:70]}")
        entry = {"id": q["id"], "question": q["question"], "mode": mode_name}

        if rag is None:
            answer = _no_rag_answer(q["question"])
            entry["answer"] = answer
            entry["retrieved_sources"] = []
            entry["hit_retrieval"] = None
        else:
            answer, hits = rag.answer_with_rag(q["question"])
            entry["answer"] = answer
            entry["retrieved_sources"] = [
                {"source": c.get("source"), "section": c.get("section", ""),
                 "score": round(score, 3)}
                for score, c in hits
            ]
            entry["hit_retrieval"] = check_retrieval(hits, q["source"])
            print(f"   retrieval: {[h['source'] for h in entry['retrieved_sources']]}")
            print(f"   hit: {entry['hit_retrieval']}")

        # Оценка ответа
        if q.get("should_refuse"):
            verdict, reason = _judge_refusal(answer, q["expected"])
        else:
            verdict, reason = judge(q["question"], q["expected"], answer)
        entry["verdict"] = verdict
        entry["judge_reason"] = reason

        # Для RAG: разбор ошибки
        if rag is not None:
            if verdict == "correct":
                entry["error_type"] = None
            elif entry["hit_retrieval"]:
                entry["error_type"] = "generation"  # нашли, но ответили неверно
            else:
                entry["error_type"] = "retrieval"   # не нашли нужный чанк
        else:
            entry["error_type"] = None if verdict == "correct" else "no_rag"

        flag = "✅" if verdict == "correct" else ("⚠️" if verdict == "partial" else "❌")
        print(f"   ответ: {answer[:120]}")
        print(f"   {flag} {verdict} — {reason[:80]}")
        if entry.get("error_type"):
            print(f"   тип ошибки: {entry['error_type']}")
        results.append(entry)

    correct = sum(1 for r in results if r["verdict"] == "correct")
    hits = sum(1 for r in results if r.get("hit_retrieval") is True)
    err_retrieval = sum(1 for r in results if r.get("error_type") == "retrieval")
    err_generation = sum(1 for r in results if r.get("error_type") == "generation")
    return {
        "mode": mode_name,
        "correct": correct,
        "total": len(results),
        "retrieval_hits": hits if rag is not None else None,
        "err_retrieval": err_retrieval if rag is not None else None,
        "err_generation": err_generation if rag is not None else None,
        "details": results,
    }


def _no_rag_answer(question):
    from rag import NO_RAG_SYSTEM
    resp = deepseek_client.chat.completions.create(
        model=DEEPSEEK_MODEL,
        messages=[
            {"role": "system", "content": NO_RAG_SYSTEM},
            {"role": "user", "content": question},
        ],
        temperature=0.0,
        max_tokens=400,
    )
    return resp.choices[0].message.content.strip()


def _judge_refusal(answer, expected):
    """Для вопроса, ответа на который НЕТ в базе: правильный ответ — отказ."""
    low = answer.lower()
    # Более гибкие маркеры: ищем паттерны "нет/не содержится/не указано" 
    # в комбинации с "документаци/контекст/информаци/данных"
    refusal_patterns = [
        r"нет\s+(информаци|данных|сведений)",
        r"не\s+(содержится|содержит|указано|упоминается|представлено)",
        r"в\s+(предоставленной\s+)?документации.{0,30}нет",
        r"не\s+могу\s+(найти|ответить)",
        r"в\s+контексте\s+нет",
        r"отсутствует",
    ]
    import re
    if any(re.search(p, low) for p in refusal_patterns):
        return "correct", "Модель корректно отказалась"
    return "incorrect", "Модель выдумала ответ вместо отказа"


# ─── Главный скрипт ──────────────────────────────────────────────────────
def main():
    print("=" * 64)
    print("  ДЕНЬ 22: RAG — 10 КОНТРОЛЬНЫХ ВОПРОСОВ")
    print("=" * 64)

    fixed_path = OUT_DIR / "index_fixed.json"
    structure_path = OUT_DIR / "index_structure.json"
    if not fixed_path.exists() or not structure_path.exists():
        print(f"❌ Индексы не найдены. Сначала: py build_pipeline.py (День 21)")
        return 1

    print("\n⚠️  Убедитесь, что VPN включён (иначе embeddings → fallback)")
    input("Enter — запускаем...")

    results = []
    results.append(run_mode("без RAG", rag=None))
    results.append(run_mode("RAG (fixed)", rag=RAG(fixed_path, top_k=TOP_K)))
    results.append(run_mode("RAG (structure)", rag=RAG(structure_path, top_k=TOP_K)))

    # ─── Итоговая сводка ─────────────────────────────────────────────
    print("\n" + "=" * 64)
    print("  ИТОГОВАЯ СВОДКА")
    print("=" * 64)
    print(f"\n{'Режим':<20} {'Correct':<10} {'Retrieval hits':<16} "
          f"{'Err retrieval':<14} {'Err generation':<14}")
    print("-" * 80)
    for r in results:
        rh = f"{r['retrieval_hits']}/{r['total']}" if r["retrieval_hits"] is not None else "—"
        er = str(r["err_retrieval"]) if r["err_retrieval"] is not None else "—"
        eg = str(r["err_generation"]) if r["err_generation"] is not None else "—"
        print(f"{r['mode']:<20} {r['correct']}/{r['total']:<8} "
              f"{rh:<16} {er:<14} {eg:<14}")

    # ─── Отчёт ───────────────────────────────────────────────────────
    report = ["# День 22. Первый RAG-запрос\n\n"]
    report.append("## Сводка по режимам\n\n")
    report.append("| Режим | Correct | Retrieval hits | Err retrieval | Err generation |\n")
    report.append("|---|---:|---:|---:|---:|\n")
    for r in results:
        rh = f"{r['retrieval_hits']}/{r['total']}" if r["retrieval_hits"] is not None else "—"
        er = str(r["err_retrieval"]) if r["err_retrieval"] is not None else "—"
        eg = str(r["err_generation"]) if r["err_generation"] is not None else "—"
        report.append(f"| {r['mode']} | {r['correct']}/{r['total']} | {rh} | {er} | {eg} |\n")

    report.append("\n## Детально по вопросам\n\n")
    for i, q in enumerate(QUESTIONS, 1):
        report.append(f"### {i}. {q['question']}\n\n")
        report.append(f"**Источник:** `{q['source'] or '—'}`, "
                      f"**эталон:** {q['expected'][:200]}\n\n")
        for r in results:
            d = next(x for x in r["details"] if x["id"] == q["id"])
            flag = "✅" if d["verdict"] == "correct" else ("⚠️" if d["verdict"] == "partial" else "❌")
            report.append(f"**{r['mode']}:** {flag} `{d['verdict']}`")
            if d.get("retrieved_sources"):
                sources = [s["source"] for s in d["retrieved_sources"]]
                report.append(f", retrieval: `{sources}`, "
                              f"hit: {d['hit_retrieval']}")
            if d.get("error_type"):
                report.append(f", **ошибка:** {d['error_type']}")
            report.append(f"\n\nОтвет: {d['answer'][:400]}\n\n")
            report.append(f"Судья: {d['judge_reason']}\n\n")

    (OUT_DIR / "day22_report.md").write_text("".join(report), encoding="utf-8")
    print(f"\n📄 Отчёт: {OUT_DIR / 'day22_report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())