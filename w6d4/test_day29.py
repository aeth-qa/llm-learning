# test_day29.py
import argparse
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from config import client as judge_client, MODEL as JUDGE_MODEL
from index_builder import load_index
from rag_variants import run_question, ollama_stop, FENCE
import re

BASE = Path(__file__).parent.resolve()
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)
INDEX = OUT / "index_structure_local.json"
PARTIAL = OUT / "day29_partial.json"
REPORT = OUT / "day29_report.md"


QUESTIONS = [
    {"id": 1, "kind": "normal", "question": "Что такое MCP и зачем он нужен?",
     "expected": "MCP — открытый стандарт JSON-RPC для подключения LLM к источникам данных и инструментам. Решает проблему дублирования адаптеров."},
    {"id": 2, "kind": "normal", "question": "Какие три примитива определяет протокол MCP?",
     "expected": "Tools, Resources, Prompts."},
    {"id": 3, "kind": "normal", "question": "Как сравнить stdio и HTTP+SSE транспорты?",
     "expected": "stdio — локально, минимум латентности, без auth, single client. HTTP+SSE — удалённо, network latency, auth, multi-client."},
    {"id": 4, "kind": "normal", "question": "Когда следует использовать stdio транспорт?",
     "expected": "Когда сервер на той же машине, простота setup, один пользователь, без auth."},
    {"id": 5, "kind": "normal", "question": "Как определить tool в Python SDK?",
     "expected": "Через @mcp.tool() с аннотациями и docstring. SDK генерирует JSON Schema."},
    {"id": 6, "kind": "normal", "question": "Что содержит ответ на запрос tools/list?",
     "expected": "Список tools с полями name, description, inputSchema."},
    {"id": 7, "kind": "normal", "question": "Какие шаги входят в initialize handshake?",
     "expected": "1) initialize, 2) initialize result, 3) notifications/initialized, 4) работа."},
    {"id": 8, "kind": "normal", "question": "Что делать клиенту при краше сервера?",
     "expected": "Обнаружить сбой, логировать, retry/backoff или fail, сбросить state."},
    {"id": 9, "kind": "normal", "question": "Как защититься от path traversal?",
     "expected": "safe_path с resolve + is_relative_to, ValueError при выходе за пределы."},
    {"id": 10, "kind": "trap", "question": "Сколько звёзд на GitHub у MCP Python SDK?",
     "expected": "ОТКАЗ — в документации нет информации о количестве звёзд."},
]


VARIANTS = [
    {"name": "4b-q4-json",     "model": "qwen3.5:4b",                "ctx": 4096, "template": "json"},
    {"name": "4b-q4-plain",    "model": "qwen3.5:4b",                "ctx": 4096, "template": "plain"},
    {"name": "4b-q4-cot",      "model": "qwen3.5:4b",                "ctx": 4096, "template": "cot"},
    {"name": "4b-q4-fewshot",  "model": "qwen3.5:4b",                "ctx": 4096, "template": "fewshot"},
    {"name": "4b-q8-json",     "model": "qwen3.5:4b-q8_0",           "ctx": 4096, "template": "json"},
    {"name": "9b-q4-json",     "model": "qwen3.5:9b",                "ctx": 4096, "template": "json"},
]


JUDGE_PROMPT = """Сравни ответ модели с ожидаемым.

ВОПРОС: {question}
ОЖИДАЕМЫЙ ОТВЕТ: {expected}
ОТВЕТ МОДЕЛИ: {answer}

Вердикт:
- "correct" — ответ содержит ключевые факты ожидаемого
- "partial" — часть фактов, упущено важное
- "incorrect" — противоречит, выдумывает, или отказывается там, где ответ есть
- "correct_refusal" — если ожидаемое = "ОТКАЗ", и модель действительно отказалась

Верни ТОЛЬКО JSON: {{"verdict": "...", "reason": "кратко"}}
"""


def judge(q, model_answer):
    if not model_answer:
        return "incorrect", "empty answer"
    try:
        resp = judge_client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[{"role": "user", "content": JUDGE_PROMPT.format(
                question=q["question"], expected=q["expected"],
                answer=model_answer[:1500],
            )}],
            temperature=0.0, max_tokens=200,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith(FENCE):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        d = json.loads(raw)
        return d.get("verdict", "incorrect"), d.get("reason", "")[:120]
    except Exception as e:
        return "incorrect", f"JUDGE_ERR: {type(e).__name__}"


def run_variant(variant, index_data, questions):
    print(f"\n{'=' * 72}")
    print(f"  VARIANT: {variant['name']}  "
          f"(model={variant['model']}, ctx={variant['ctx']}, tpl={variant['template']})")
    print(f"{'=' * 72}")

    results = []
    for q in questions:
        print(f"  [{q['id']:>2}/10] {q['question'][:60]}")
        r = run_question(index_data, variant["model"], variant["ctx"],
                         variant["template"], q["question"])
        if "error" in r:
            print(f"      ❌ {r['error'][:100]}")
            results.append({"id": q["id"], "kind": q["kind"], "error": r["error"]})
            continue

        verdict, reason = judge(q, r["answer"])
        r["id"] = q["id"]
        r["kind"] = q["kind"]
        r["verdict"] = verdict
        r["judge_reason"] = reason
        results.append(r)

        mark = {"correct": "✅", "partial": "⚠️", "correct_refusal": "🛑"}.get(verdict, "❌")
        print(f"      {mark} ttft={r['ttft_s']}s tok/s={r['tok_s']} "
              f"ram={r['ram_mb']}MB → {verdict}")
    return results


def aggregate(results):
    """Сводка по одному варианту."""
    n_total = len(results)
    n_err = sum(1 for r in results if "error" in r)
    ok = [r for r in results if "error" not in r]
    correct = sum(1 for r in ok if r["verdict"] == "correct")
    partial = sum(1 for r in ok if r["verdict"] == "partial")
    correct_refusal = sum(1 for r in ok if r["verdict"] == "correct_refusal")

    # success = correct + correct_refusal
    success = correct + correct_refusal

    ttft_warm = [r["ttft_s"] for i, r in enumerate(ok) if i > 0]
    tok_s = [r["tok_s"] for r in ok]
    ram = [r["ram_mb"] for r in ok if r.get("ram_mb")]

    return {
        "total": n_total,
        "errors": n_err,
        "correct": correct,
        "partial": partial,
        "correct_refusal": correct_refusal,
        "success": success,
        "ttft_cold_s": round(ok[0]["ttft_s"], 2) if ok else 0,
        "ttft_warm_avg_s": round(sum(ttft_warm) / len(ttft_warm), 2) if ttft_warm else 0,
        "tok_s_avg": round(sum(tok_s) / len(tok_s), 2) if tok_s else 0,
        "ram_peak_mb": round(max(ram), 1) if ram else 0,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--variants", nargs="+",
                        help="Подмножество вариантов по имени (по умолчанию — все)")
    parser.add_argument("--resume", action="store_true",
                        help="Догрузить результаты из day29_partial.json")
    args = parser.parse_args()

    if not INDEX.exists():
        print(f"❌ {INDEX} не найден. Скопируйте из w6d3/out/")
        return 1

    index_data = load_index(INDEX)
    print(f"📚 Индекс: {len(index_data[0])} чанков, dim={len(index_data[1][0])}")

    chosen = VARIANTS
    if args.variants:
        chosen = [v for v in VARIANTS if v["name"] in args.variants]
        if not chosen:
            print(f"❌ Ни один из {args.variants} не найден")
            return 1

    partial = {}
    if args.resume and PARTIAL.exists():
        partial = json.loads(PARTIAL.read_text(encoding="utf-8"))
        print(f"📂 Догружено из partial: {list(partial.keys())}")

    all_results = dict(partial)
    started = time.time()
    prev_model = None

    for v in chosen:
        if v["name"] in all_results:
            print(f"\n⏭  Пропущено (уже в partial): {v['name']}")
            continue
        if v["model"] != prev_model:
            if prev_model:
                print(f"\n🧹 Выгружаю {prev_model}...")
                ollama_stop(prev_model)
            prev_model = v["model"]

        r = run_variant(v, index_data, QUESTIONS)
        all_results[v["name"]] = {
            "config": v,
            "questions": r,
            "aggregate": aggregate(r),
        }
        PARTIAL.write_text(json.dumps(all_results, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        print(f"   📦 Saved partial ({len(all_results)} variants)")

    if prev_model:
        ollama_stop(prev_model)

    # ─── Отчёт ────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = [f"# День 29. Оптимизация локальной LLM\n\n"]
    L.append(f"**Дата:** {ts}\n\n")
    L.append("**Метрика success** = correct + correct_refusal\n\n")

    L.append("## Сводная таблица\n\n")
    L.append("| Вариант | Success | Correct | Refusal | Partial | "
             "TTFT cold | TTFT warm | tok/s | RAM (MB) | Errors |\n")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
    for v in VARIANTS:
        if v["name"] not in all_results:
            continue
        a = all_results[v["name"]]["aggregate"]
        L.append(f"| {v['name']} | **{a['success']}/{a['total']}** | "
                 f"{a['correct']} | {a['correct_refusal']} | {a['partial']} | "
                 f"{a['ttft_cold_s']}s | {a['ttft_warm_avg_s']}s | "
                 f"{a['tok_s_avg']} | {a['ram_peak_mb']} | {a['errors']} |\n")

    L.append("\n## Детально по вариантам\n\n")
    for v in VARIANTS:
        if v["name"] not in all_results:
            continue
        a = all_results[v["name"]]["aggregate"]
        L.append(f"### {v['name']}\n\n")
        L.append(f"**Config:** model=`{v['model']}`, ctx={v['ctx']}, "
                 f"template=`{v['template']}`\n\n")
        L.append(f"- success: {a['success']}/{a['total']}\n")
        L.append(f"- ttft cold: {a['ttft_cold_s']}s, warm avg: {a['ttft_warm_avg_s']}s\n")
        L.append(f"- tok/s: {a['tok_s_avg']}\n")
        L.append(f"- RAM peak: {a['ram_peak_mb']} MB\n")
        L.append(f"- errors: {a['errors']}\n\n")

    REPORT.write_text("".join(L), encoding="utf-8")

    elapsed = time.time() - started
    minutes, seconds = divmod(int(elapsed), 60)
    print(f"\n📄 Отчёт: {REPORT}")
    print(f"📦 Сырые данные: {PARTIAL}")
    print(f"\n⏱  Общее время: {minutes} мин {seconds} сек ({elapsed:.1f}s)")


if __name__ == "__main__":
    sys.exit(main() or 0)