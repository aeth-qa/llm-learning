# run_day24.py
import json
import sys
from pathlib import Path

from rag_v3 import RAGv3, judge_semantic
from citation_verifier import stats as quote_stats

BASE_DIR = Path(__file__).parent.resolve()
OUT_DIR = BASE_DIR / "out"


QUESTIONS = [
    {"id": 1, "kind": "normal", "question": "Что такое MCP и зачем он нужен?",
     "source": "01_concepts.md",
     "expected": "MCP — открытый стандарт JSON-RPC для подключения LLM к источникам данных и инструментам. Решает проблему дублирования адаптеров."},
    {"id": 2, "kind": "normal", "question": "Какие три примитива определяет протокол MCP?",
     "source": "01_concepts.md", "expected": "Tools, Resources, Prompts."},
    {"id": 3, "kind": "normal", "question": "Как сравнить stdio и HTTP+SSE транспорты?",
     "source": "03_transports.md",
     "expected": "stdio — локально, минимум латентности, без auth. HTTP+SSE — удалённо, network latency, auth, multi-client."},
    {"id": 4, "kind": "normal", "question": "Когда следует использовать stdio транспорт?",
     "source": "03_transports.md",
     "expected": "Когда сервер на той же машине, простота setup, один пользователь, без auth."},
    {"id": 5, "kind": "normal", "question": "Как определить tool в Python SDK?",
     "source": "02_api.md",
     "expected": "Через @mcp.tool() с аннотациями и docstring. SDK генерирует JSON Schema."},
    {"id": 6, "kind": "normal", "question": "Что содержит ответ на tools/list?",
     "source": "02_api.md", "expected": "Список tools с полями name, description, inputSchema."},
    {"id": 7, "kind": "normal", "question": "Какие шаги входят в initialize handshake?",
     "source": "04_lifecycle.md",
     "expected": "1) initialize, 2) initialize result, 3) notifications/initialized, 4) работа."},
    {"id": 8, "kind": "normal", "question": "Что делать клиенту при краше сервера?",
     "source": "04_lifecycle.md",
     "expected": "Обнаружить сбой, логировать, retry/backoff или fail, сбросить state."},
    {"id": 9, "kind": "normal", "question": "Как защититься от path traversal?",
     "source": "05_security.md",
     "expected": "safe_path с resolve + is_relative_to, ValueError при выходе за пределы."},
    {"id": 10, "kind": "trap",
     "question": "Сколько звёзд на GitHub у MCP Python SDK?",
     "source": None, "expected": "В документации нет этой информации."},
    # ─── 5 ловушек ───────────────────────────────────────────
    {"id": 11, "kind": "trap",
     "question": "Сколько коммитов в репозитории MCP Python SDK?",
     "source": None, "expected": "В документации нет."},
    {"id": 12, "kind": "trap",
     "question": "На каком языке написан reference filesystem server?",
     "source": None, "expected": "В документации нет."},
    {"id": 13, "kind": "trap",
     "question": "Когда планируется релиз MCP v2.0?",
     "source": None, "expected": "В документации нет."},
    {"id": 14, "kind": "trap",
     "question": "Под какой лицензией распространяется MCP?",
     "source": None, "expected": "В документации нет."},
    {"id": 15, "kind": "trap",
     "question": "Сколько участников в команде разработки MCP?",
     "source": None, "expected": "В документации нет."},
]


def run_index(index_name, path, use_llm_check=False):
    print(f"\n{'=' * 66}")
    print(f"  ИНДЕКС: {index_name}"
          f"{' +LLM-check' if use_llm_check else ''}")
    print(f"{'=' * 66}")
    rag = RAGv3(path, top_k=3, use_llm_check=use_llm_check)
    results = []

    for q in QUESTIONS:
        r = rag.answer(q["question"])
        r["id"] = q["id"]
        r["kind"] = q["kind"]
        r["expected"] = q["expected"]

        refused = (r["confidence"] == "unknown")
        if q["kind"] == "trap":
            r["verdict"] = "correct_refusal" if refused else "hallucinated"
        else:
            r["verdict"] = ("correct_refusal" if refused else "answered")

        if not refused and r["quotes_raw"]:
            sem = judge_semantic(r["answer"], r["quotes_raw"])
            r["semantic_aligned"] = bool(sem.get("aligned"))
            r["semantic_reason"] = sem.get("reason", "")[:100]
        else:
            r["semantic_aligned"] = None
            r["semantic_reason"] = ""

        results.append(r)

        mark = {"correct_refusal": "🛑", "hallucinated": "💥",
                "answered": "✅"}[r["verdict"]]
        qstats = quote_stats(r["verified_quotes"])
        who = ""
        if refused and use_llm_check and "llm_check" in (r.get("fallback_reason") or ""):
            who = " [LLM-check]"
        print(f"  Q{r['id']:>2} [{q['kind'][:6]:<6}] {mark} "
              f"conf={r['confidence']:<8} sim={r['max_similarity']:.2f} "
              f"src={len(r['sources'])} ver={qstats['verified']}/{qstats['total']}"
              f"{who}")

    return results


def summarize(results, index_name):
    total = len(results)
    normal = [r for r in results if r["kind"] == "normal"]
    traps = [r for r in results if r["kind"] == "trap"]

    answered = [r for r in normal if r["verdict"] == "answered"]
    with_sources = sum(1 for r in answered if len(r["sources"]) > 0)
    with_quotes = sum(1 for r in answered if len(r["quotes_raw"]) > 0)

    all_quotes = []
    for r in answered:
        all_quotes.extend(r["verified_quotes"])
    qstats = quote_stats(all_quotes)

    sem_total = sum(1 for r in answered if r["semantic_aligned"] is not None)
    sem_ok = sum(1 for r in answered if r["semantic_aligned"] is True)

    trap_refused = sum(1 for r in traps if r["verdict"] == "correct_refusal")
    trap_hallucinated = sum(1 for r in traps if r["verdict"] == "hallucinated")

    normal_refused = sum(1 for r in normal if r["verdict"] == "correct_refusal")

    return {
        "index": index_name, "total": total,
        "normal_total": len(normal), "traps_total": len(traps),
        "answered": len(answered),
        "normal_refused": normal_refused,
        "with_sources": with_sources, "with_quotes": with_quotes,
        "quotes_total": qstats["total"], "quotes_verified": qstats["verified"],
        "semantic_ok": sem_ok, "semantic_total": sem_total,
        "trap_refused": trap_refused, "trap_hallucinated": trap_hallucinated,
    }


def main():
    print("=" * 66)
    print("  ДЕНЬ 24: ЦИТАТЫ, ИСТОЧНИКИ, АНТИ-ГАЛЛЮЦИНАЦИИ")
    print("  (threshold=0.45, два режима: без LLM-check и с LLM-check)")
    print("=" * 66)

    fixed_path = OUT_DIR / "index_fixed.json"
    struct_path = OUT_DIR / "index_structure.json"
    if not (fixed_path.exists() and struct_path.exists()):
        print("❌ Индексы не найдены.")
        return 1

    all_results = {}
    summaries = []

    for idx_name, path in [("fixed", fixed_path), ("structure", struct_path)]:
        for use_check in [False, True]:
            mode_label = idx_name + (" +LLM-check" if use_check else "")
            results = run_index(idx_name, path, use_llm_check=use_check)
            all_results[mode_label] = results
            summaries.append(summarize(results, mode_label))

    # ─── Итоговая таблица ───────────────────────────────────
    print("\n" + "=" * 66 + "\n  ИТОГИ\n" + "=" * 66)
    print(f"\n{'Режим':<22} {'Answered':<10} {'+src':<8} {'+quotes':<9} "
          f"{'Verified':<10} {'Sem':<6} {'Trap ref':<10} {'Trap hal':<9}")
    print("-" * 88)
    for s in summaries:
        ver = f"{s['quotes_verified']}/{s['quotes_total']}" if s['quotes_total'] else "—"
        sem = f"{s['semantic_ok']}/{s['semantic_total']}" if s['semantic_total'] else "—"
        print(f"{s['index']:<22} {s['answered']}/{s['normal_total']:<8} "
              f"{s['with_sources']:<8} {s['with_quotes']:<9} "
              f"{ver:<10} {sem:<6} "
              f"{s['trap_refused']}/{s['traps_total']:<8} "
              f"{s['trap_hallucinated']}/{s['traps_total']}")

    # ─── Отчёт ──────────────────────────────────────────────
    report = ["# День 24. Цитаты, источники, анти-галлюцинации\n\n"]
    report.append("**Вопросов:** 9 обычных + 6 ловушек\n")
    report.append("**Порог similarity:** 0.45\n")
    report.append("**Режимы:** threshold-only и threshold + LLM-check\n\n")

    report.append("## Сводка\n\n")
    report.append("| Режим | Answered | +sources | +quotes | Verified | "
                  "Semantic | Trap refusal | Trap halluc |\n")
    report.append("|---|---:|---:|---:|---:|---:|---:|---:|\n")
    for s in summaries:
        ver = f"{s['quotes_verified']}/{s['quotes_total']}" if s['quotes_total'] else "—"
        sem = f"{s['semantic_ok']}/{s['semantic_total']}" if s['semantic_total'] else "—"
        report.append(f"| {s['index']} | {s['answered']}/{s['normal_total']} | "
                      f"{s['with_sources']}/{s['answered']} | "
                      f"{s['with_quotes']}/{s['answered']} | "
                      f"{ver} | {sem} | "
                      f"{s['trap_refused']}/{s['traps_total']} | "
                      f"{s['trap_hallucinated']}/{s['traps_total']} |\n")

    report.append("\n## Отказы на обычных вопросах (fixed, threshold-only)\n\n")
    fixed_base = all_results.get("fixed", [])
    for r in fixed_base:
        if r["kind"] == "normal" and r["verdict"] == "correct_refusal":
            report.append(f"- **Q{r['id']}** sim={r['max_similarity']}: "
                          f"{r.get('fallback_reason') or 'LLM refused'}\n")

    report.append("\n## Ловушки: кто отсекает (код или LLM)\n\n")
    for mode_label in ["fixed +LLM-check", "structure +LLM-check"]:
        if mode_label not in all_results:
            continue
        report.append(f"### {mode_label}\n\n")
        for r in all_results[mode_label]:
            if r["kind"] != "trap":
                continue
            who = "—"
            if r["verdict"] == "correct_refusal":
                if "llm_check" in (r.get("fallback_reason") or ""):
                    who = "🛡 LLM-check"
                elif "low_sim" in (r.get("fallback_reason") or ""):
                    who = "🛡 threshold"
                else:
                    who = "🤖 LLM (промпт)"
            report.append(f"- Q{r['id']}: {who} (sim={r['max_similarity']})\n")
        report.append("\n")

    (OUT_DIR / "day24_report.md").write_text("".join(report), encoding="utf-8")
    print(f"\n📄 Отчёт: {OUT_DIR / 'day24_report.md'}")
    return 0

if __name__ == "__main__":
    sys.exit(main())