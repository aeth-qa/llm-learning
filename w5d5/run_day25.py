# run_day25.py
import json
import sys
from pathlib import Path

from chat_rag import ChatRAG
from task_memory import TaskMemory
from query_context import reconstruct

BASE_DIR = Path(__file__).parent.resolve()
OUT_DIR = BASE_DIR / "out"


SCENARIOS = {
    "transports": {
        "expected_source": "03_transports.md",
        "questions": [
            ("Что такое MCP транспорты?", False),
            ("Какие есть варианты транспортов?", False),
            ("А какой из них выбрать для локальной разработки?", True),
            ("А чем он отличается от удалённого варианта?", True),
            ("А как это настроить?", True),
            ("А в проде так же?", True),
            ("А что с аутентификацией там?", True),
            ("В каком случае лучше выбрать первый вариант?", True),
            ("А если клиентов несколько?", True),
            ("А как отлаживать это?", True),
        ],
    },
    "tools_api": {
        "expected_source": "02_api.md",
        "questions": [
            ("Что такое tools в MCP?", False),
            ("Как их определять в Python?", False),
            ("А как SDK узнаёт параметры?", True),
            ("А что попадает в ответ tools/list?", True),
            ("А как клиент это кэширует?", True),
            ("А если сервер меняет набор инструментов?", True),
            ("Как выбрать правильный tool для задачи?", True),
            ("А если параметры невалидные?", True),
            ("А что если tool делает слишком много?", True),
            ("А можно пример кода?", True),
        ],
    },
}


def run_scenario(scenario_name, config, chat):
    print(f"\n{'=' * 66}")
    print(f"  СЦЕНАРИЙ: {scenario_name}")
    print(f"{'=' * 66}")

    memory = TaskMemory()
    expected = config["expected_source"]
    results = []

    for i, (question, is_incomplete) in enumerate(config["questions"], 1):
        print(f"\n[{i}/{len(config['questions'])}] {'🔗 ' if is_incomplete else '  '}"
              f"USER: {question}")

        # 1. Память задачи
        memory.update(question)

        # 2. Реконструкция вопроса
        reconstructed = reconstruct(question, memory.history_text())
        if reconstructed.lower() != question.lower():
            print(f"    🔄 → {reconstructed}")

        # 3. Сравнение retrieval (raw vs recon vs combined)
        comp = chat.retrieve_both(question, reconstructed)
        raw_hit = expected in comp["raw_sources"]
        rec_hit = expected in comp["rec_sources"]
        combined_hit = expected in comp["combined_sources"]
        print(f"    retrieval raw:      {comp['raw_sources']} "
              f"(hit: {'✓' if raw_hit else '✗'}, sim={comp['raw_top1_sim']})")
        print(f"    retrieval recon:    {comp['rec_sources']} "
              f"(hit: {'✓' if rec_hit else '✗'}, sim={comp['rec_top1_sim']})")
        print(f"    retrieval combined: {comp['combined_sources']} "
              f"(hit: {'✓' if combined_hit else '✗'})")

        # 4. Ответ (combined retrieval внутри)
        answer = chat.answer(question, reconstructed, memory.summary_text())
        answer_text = answer["answer"]
        sources = answer["sources"]
        print(f"    ANSWER: {answer_text[:150]}")
        print(f"    SOURCES: {[(s['source'], s['section']) for s in sources]}")

        # 5. В память
        memory.add_user(question, reconstructed)
        memory.add_assistant(answer_text, sources)

        results.append({
            "id": i, "question": question, "reconstructed": reconstructed,
            "is_incomplete": is_incomplete,
            "raw_hit": raw_hit,
            "rec_hit": rec_hit,
            "combined_hit": combined_hit,
            "raw_sources": comp["raw_sources"],
            "rec_sources": comp["rec_sources"],
            "combined_sources": comp["combined_sources"],
            "raw_sim": comp["raw_top1_sim"],
            "rec_sim": comp["rec_top1_sim"],
            "answer": answer_text,
            "confidence": answer["confidence"],
            "sources": sources,
            "goal_at_step": memory.goal,
            "fallback": answer.get("fallback"),
        })

    return {
        "scenario": scenario_name,
        "expected_source": expected,
        "results": results,
        "final_memory": {
            "goal": memory.goal,
            "current_topic": memory.current_topic,
            "constraints": memory.constraints,
            "clarifications": memory.clarifications,
        },
    }


def summarize(results, expected):
    total = len(results)
    incomplete = [r for r in results if r["is_incomplete"]]
    raw_hits = sum(r["raw_hit"] for r in results)
    rec_hits = sum(r["combined_hit"] for r in results)   # ← combined
    win = sum(1 for r in incomplete if not r["raw_hit"] and r["combined_hit"])
    win_denom = sum(1 for r in incomplete if not r["raw_hit"]) or 1
    with_sources = sum(1 for r in results if r["sources"])
    refused = sum(1 for r in results if r["confidence"] == "unknown")
    return {
        "total": total, "incomplete": len(incomplete),
        "raw_hits": raw_hits, "rec_hits": rec_hits,
        "win": win, "win_denom": win_denom,
        "with_sources": with_sources, "refused": refused,
    }


def main():
    print("=" * 66)
    print("  ДЕНЬ 25: МИНИ-ЧАТ С RAG + ПАМЯТЬЮ")
    print("=" * 66)

    struct_path = OUT_DIR / "index_structure.json"
    if not struct_path.exists():
        print("❌ Индекс не найден. Скопируйте w5d4/out/index_structure.json")
        return 1

    chat = ChatRAG(struct_path, top_k=3, sim_threshold=0.15, use_llm_check=True)

    results = []
    for scenario_name, config in SCENARIOS.items():
        results.append(run_scenario(scenario_name, config, chat))

    # ─── Итоговая сводка ─────────────────────────────────────
    print("\n" + "=" * 66 + "\n  ИТОГИ\n" + "=" * 66)
    summaries = []
    for r in results:
        s = summarize(r["results"], r["expected_source"])
        s["scenario"] = r["scenario"]
        s["final_goal"] = r["final_memory"]["goal"]
        summaries.append(s)

    print(f"\n{'Сценарий':<14} {'Всего':<6} {'Incompl':<8} {'Raw':<7} "
          f"{'Combined':<9} {'Win':<10} {'+src':<6} {'Refused':<8}")
    print("-" * 90)
    for s in summaries:
        win_str = f"{s['win']}/{s['win_denom']}"
        print(f"{s['scenario']:<14} {s['total']:<6} {s['incomplete']:<8} "
              f"{s['raw_hits']}/{s['total']:<7} {s['rec_hits']}/{s['total']:<8} "
              f"{win_str:<10} {s['with_sources']}/{s['total']:<7} {s['refused']}")

    # ─── Отчёт ───────────────────────────────────────────────
    report = ["# День 25. Мини-чат с RAG + памятью\n\n"]
    report.append(f"**Индекс:** structure\n")
    report.append(f"**Порог:** 0.15, LLM-check: включён\n")
    report.append(f"**Сценариев:** {len(SCENARIOS)}\n\n")

    report.append("## Сводка по сценариям\n\n")
    report.append("| Сценарий | Всего | Неполных | Raw hit@3 | Recon hit@3 | "
                  "Win (raw ✗ → recon ✓) | Sources | Refused |\n")
    report.append("|---|---:|---:|---:|---:|---:|---:|---:|\n")
    for s in summaries:
        report.append(
            f"| {s['scenario']} | {s['total']} | {s['incomplete']} | "
            f"{s['raw_hits']}/{s['total']} | {s['rec_hits']}/{s['total']} | "
            f"{s['win']}/{s['win_denom']} | {s['with_sources']}/{s['total']} | "
            f"{s['refused']} |\n"
        )

    report.append("\n## Детально по вопросам\n\n")
    for r in results:
        report.append(f"### Сценарий: {r['scenario']}\n\n")
        for x in r["results"]:
            mark_r = "✓" if x["raw_hit"] else "✗"
            mark_rc = "✓" if x["rec_hit"] else "✗"
            tag = "🔗" if x["is_incomplete"] else "  "
            report.append(f"**{tag} Q{x['id']}.** {x['question']}\n\n")
            if x["reconstructed"] != x["question"]:
                report.append(f"- 🔄 Восстановлено: *{x['reconstructed']}*\n")
            report.append(f"- Raw retrieval: {mark_r} "
                          f"`{x['raw_sources']}` (sim={x['raw_sim']})\n")
            report.append(f"- Recon retrieval: {mark_rc} "
                          f"`{x['rec_sources']}` (sim={x['rec_sim']})\n")
            report.append(f"- Ответ: {x['answer'][:300]}\n")
            report.append(f"- Sources: {[(s['source'], s['section']) for s in x['sources']]}\n")
            report.append(f"- Confidence: {x['confidence']}\n\n")

    report.append("\n## Финальная память задачи\n\n")
    for r in results:
        report.append(f"### {r['scenario']}\n\n")
        m = r["final_memory"]
        report.append(f"- **Цель:** {m['goal']}\n")
        report.append(f"- **Текущая тема:** {m['current_topic']}\n")
        report.append(f"- **Ограничения:** {m['constraints']}\n")
        report.append(f"- **Уточнено:** {m['clarifications'][:5]}\n\n")

    (OUT_DIR / "day25_report.md").write_text("".join(report), encoding="utf-8")
    print(f"\n📄 Отчёт: {OUT_DIR / 'day25_report.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())