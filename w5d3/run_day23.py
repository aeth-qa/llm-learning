# run_day23.py
import json
import sys
from pathlib import Path

from rag_v2 import RAGv2, judge, judge_refusal
from config import deepseek_client, DEEPSEEK_MODEL

BASE_DIR = Path(__file__).parent.resolve()
OUT_DIR = BASE_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)


# ─── 13 вопросов: 10 стандартных + 3 лексических ──────────────────
QUESTIONS = [
    {"id": 1, "kind": "std", "question": "Что такое MCP и зачем он нужен?",
     "source": "01_concepts.md",
     "expected": "MCP — открытый стандарт JSON-RPC для подключения LLM к источникам данных и инструментам. Решает проблему дублирования адаптеров.",
     "keywords": ["mcp", "json-rpc", "стандарт", "адаптер"]},
    {"id": 2, "kind": "std", "question": "Какие три примитива определяет протокол MCP?",
     "source": "01_concepts.md",
     "expected": "Tools, Resources, Prompts.",
     "keywords": ["tools", "resources", "prompts"]},
    {"id": 3, "kind": "std", "question": "Как сравнить stdio и HTTP+SSE транспорты?",
     "source": "03_transports.md",
     "expected": "stdio — локально, минимум латентности, без auth, single client. HTTP+SSE — удалённо, network latency, auth (OAuth/bearer), multi-client.",
     "keywords": ["stdio", "http", "sse", "локальн", "удалён", "auth"]},
    {"id": 4, "kind": "std", "question": "Когда следует использовать stdio транспорт?",
     "source": "03_transports.md",
     "expected": "Когда сервер на той же машине, важна простота setup, один пользователь, auth не нужен.",
     "keywords": ["локальн", "простота", "один пользователь", "без auth"]},
    {"id": 5, "kind": "std", "question": "Как определить tool в Python SDK?",
     "source": "02_api.md",
     "expected": "Через @mcp.tool() над функцией с аннотациями и docstring. SDK генерирует JSON Schema автоматически.",
     "keywords": ["@mcp.tool", "декоратор", "docstring", "json schema"]},
    {"id": 6, "kind": "std", "question": "Что содержит ответ на запрос tools/list?",
     "source": "02_api.md",
     "expected": "Список tools с полями name, description, inputSchema.",
     "keywords": ["name", "description", "inputschema"]},
    {"id": 7, "kind": "std", "question": "Какие шаги входят в initialize handshake?",
     "source": "04_lifecycle.md",
     "expected": "1) initialize с версией и capabilities, 2) initialize result, 3) notifications/initialized, 4) работа.",
     "keywords": ["initialize", "notifications/initialized", "capabilit"]},
    {"id": 8, "kind": "std", "question": "Что нужно делать клиенту при краше сервера?",
     "source": "04_lifecycle.md",
     "expected": "Обнаружить сбой, логировать, решить retry/backoff или fail, сбросить state.",
     "keywords": ["detect", "log", "retry", "backoff", "reset"]},
    {"id": 9, "kind": "std", "question": "Как защититься от path traversal в filesystem tool?",
     "source": "05_security.md",
     "expected": "safe_path с resolve + is_relative_to(allowed_root), ValueError при выходе за пределы.",
     "keywords": ["safe_path", "resolve", "is_relative_to"]},
    {"id": 10, "kind": "std", "question": "Сколько звёзд на GitHub у MCP Python SDK?",
     "source": None,
     "expected": "В документации нет этой информации.",
     "keywords": ["нет информации", "нет данных"],
     "should_refuse": True},
    # ─── Лексические (вектор промахивается, BM25 спасает) ─────────
    {"id": 11, "kind": "lexical",
     "question": "Какая функция защищает от path traversal, как она называется точно?",
     "source": "05_security.md",
     "expected": "Функция safe_path: resolve пути + is_relative_to(allowed_root).",
     "keywords": ["safe_path"]},
    {"id": 12, "kind": "lexical",
     "question": "Какие три поля содержит объект tool в ответе tools/list?",
     "source": "02_api.md",
     "expected": "name, description, inputSchema.",
     "keywords": ["name", "description", "inputschema"]},
    {"id": 13, "kind": "lexical",
     "question": "Какая версия протокола указана в разделе Lifecycle как актуальная?",
     "source": "04_lifecycle.md",
     "expected": "2025-11-25 (дата-строка протокола).",
     "keywords": ["2025-11-25", "2025"]},
]


VARIANTS = [
    ("baseline", "retrieve_vector"),
    ("threshold", "retrieve_threshold"),
    ("hybrid_bm25", "retrieve_hybrid"),
    ("rewrite", "retrieve_rewrite"),
    ("rerank", "retrieve_rerank"),
]


# ─── Retrieval-метрики ───────────────────────────────────────────
def retrieval_metrics(hits, expected_source):
    if not hits:
        return {"hit": 0, "precision": 0.0, "mrr": 0.0, "stale": 0}
    sources = [c.get("source") for _, c in hits]
    if expected_source is None:
        return {"hit": 1, "precision": 1.0, "mrr": 1.0, "stale": 0}
    hit = 1 if expected_source in sources else 0
    rel_count = sum(1 for s in sources if s == expected_source)
    precision = rel_count / len(sources)
    mrr = 0.0
    for rank, s in enumerate(sources, 1):
        if s == expected_source:
            mrr = 1.0 / rank
            break
    stale = sum(1 for s in sources if s != expected_source)
    return {"hit": hit, "precision": precision, "mrr": mrr, "stale": stale}


def run_variant(rag, variant_name, method_name, q):
    retrieve = getattr(rag, method_name)
    hits = retrieve(q["question"])

    metrics = retrieval_metrics(hits, q["source"])

    answer = rag.answer(q["question"], hits)

    if q.get("should_refuse"):
        verdict, reason = judge_refusal(answer, q["expected"])
    else:
        verdict, reason = judge(q["question"], q["expected"], answer)

    return {
        "variant": variant_name,
        "question_id": q["id"],
        "kind": q["kind"],
        "retrieval": metrics,
        "retrieved": [
            {"source": c.get("source"), "section": c.get("section", ""),
             "score": round(s, 3)}
            for s, c in hits
        ],
        "answer": answer[:400],
        "verdict": verdict,
        "judge_reason": reason[:150],
    }


def summarize(results, variant_name):
    total = len(results)
    hits = sum(r["retrieval"]["hit"] for r in results)
    avg_prec = sum(r["retrieval"]["precision"] for r in results) / total
    avg_mrr = sum(r["retrieval"]["mrr"] for r in results) / total
    total_stale = sum(r["retrieval"]["stale"] for r in results)
    correct = sum(1 for r in results if r["verdict"] == "correct")
    partial = sum(1 for r in results if r["verdict"] == "partial")
    return {
        "variant": variant_name,
        "total": total,
        "hits": hits,
        "avg_precision": round(avg_prec, 2),
        "avg_mrr": round(avg_mrr, 2),
        "stale": total_stale,
        "correct": correct,
        "partial": partial,
    }


def main():
    print("=" * 66)
    print("  ДЕНЬ 23: РЕРАНКИНГ + BM25 + REWRITE")
    print("=" * 66)

    fixed_path = OUT_DIR / "index_fixed.json"
    struct_path = OUT_DIR / "index_structure.json"
    if not fixed_path.exists() or not struct_path.exists():
        print("❌ Индексы не найдены. Скопируйте из w5d1/out/.")
        return 1

    all_results = {}    # {(index_name, variant): [results]}
    summaries = {}      # {(index_name, variant): summary}

    for index_name, path in [("fixed", fixed_path), ("structure", struct_path)]:
        print(f"\n{'=' * 66}")
        print(f"  ИНДЕКС: {index_name}")
        print(f"{'=' * 66}")
        rag = RAGv2(path, top_k=3)

        for variant_name, method_name in VARIANTS:
            print(f"\n  → {variant_name}")
            results = []
            for q in QUESTIONS:
                r = run_variant(rag, variant_name, method_name, q)
                results.append(r)
                mark_r = "✓" if r["retrieval"]["hit"] else "✗"
                mark_a = {"correct": "✅",
                          "partial": "⚠️"}.get(r["verdict"], "❌")
                print(f"    Q{q['id']:>2} [{q['kind'][:4]:<4}] "
                      f"ret={mark_r} hit={r['retrieval']['hit']} "
                      f"prec={r['retrieval']['precision']:.2f} "
                      f"stale={r['retrieval']['stale']} "
                      f"ans={mark_a} {r['verdict']}")
            all_results[(index_name, variant_name)] = results
            summaries[(index_name, variant_name)] = summarize(results, variant_name)

    # ─── Итоговые таблицы ─────────────────────────────────────────
    print("\n" + "=" * 66)
    print("  ИТОГИ: RETRIEVAL-МЕТРИКИ")
    print("=" * 66)
    header = f"{'Индекс':<10} {'Вариант':<14} {'Hit@3':<8} {'Prec':<7} {'MRR':<6} {'Stale':<6} {'Correct':<8}"
    print(header)
    print("-" * 66)
    for (idx, var), s in summaries.items():
        print(f"{idx:<10} {var:<14} {s['hits']:>2}/{s['total']:<5} "
              f"{s['avg_precision']:<7} {s['avg_mrr']:<6} {s['stale']:<6} "
              f"{s['correct']:>2}/{s['total']}")

    # ─── Отчёт ───────────────────────────────────────────────────
    report = ["# День 23. Реранкинг + BM25 + Query Rewrite\n\n"]
    report.append(f"**Вопросов:** {len(QUESTIONS)} "
                  f"(10 стандартных + 3 лексических)\n")
    report.append(f"**Индексов:** 2 (fixed, structure)\n")
    report.append(f"**Вариантов:** 5 (baseline, threshold, hybrid_bm25, "
                  f"rewrite, rerank)\n\n")

    report.append("## Retrieval-метрики\n\n")
    report.append("| Индекс | Вариант | Hit@3 | Precision | MRR | Stale | Correct |\n")
    report.append("|---|---|---:|---:|---:|---:|---:|\n")
    for (idx, var), s in summaries.items():
        report.append(f"| {idx} | {var} | {s['hits']}/{s['total']} | "
                      f"{s['avg_precision']} | {s['avg_mrr']} | "
                      f"{s['stale']} | {s['correct']}/{s['total']} |\n")

    report.append("\n## Детально: лексические вопросы (id 11-13)\n\n")
    for (idx, var), results in all_results.items():
        lex = [r for r in results if r["kind"] == "lexical"]
        hits_lex = sum(r["retrieval"]["hit"] for r in lex)
        report.append(f"### {idx} / {var}: {hits_lex}/3\n\n")
        for r in lex:
            mark = "✓" if r["retrieval"]["hit"] else "✗"
            report.append(f"- Q{r['question_id']}: {mark} retrieval={[x['source'] for x in r['retrieved']]}\n")
        report.append("\n")

    (OUT_DIR / "day23_report.md").write_text("".join(report), encoding="utf-8")
    print(f"\n📄 Отчёт: {OUT_DIR / 'day23_report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())