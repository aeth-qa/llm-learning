# run_day28.py
import json
import re
import sys
from datetime import datetime
from pathlib import Path

from rag_local import LocalRAG, GEN_MODEL

BASE = Path(__file__).parent.resolve()
OUT = BASE / "out"
OUT.mkdir(exist_ok=True)
REPORT = OUT / "day28_report.md"
RAW = OUT / "day28_raw.json"


# Паттерны отказа — из Дня 24 (judge_refusal)
REFUSAL_PATTERNS = [
    r"нет\s+(информаци|данных|сведений)",
    r"не\s+(содержится|содержит|указано|упоминается|представлено)",
    r"в\s+(предоставленном\s+)?(контексте|документации).{0,40}нет",
    r"отсутствует",
    r"не\s+указан",
    r"не\s+упоминает",
    r"не\s+содержит\s+информац",
    r"информаци.{0,20}отсутствует",
]


def is_text_refusal(text):
    """Проверяет, отказалась ли модель по тексту ответа."""
    low = (text or "").lower()
    return any(re.search(p, low) for p in REFUSAL_PATTERNS)


def classify_trap(r):
    """Вердикт для trap-вопроса: refusal или hallucinated.
    Учитывает и confidence, и текст."""
    if r["confidence"] == "unknown":
        return "correct_refusal", "confidence"
    if is_text_refusal(r.get("answer", "")):
        return "correct_refusal", "text"
    return "hallucinated", "neither"


def classify_normal(r):
    """Вердикт для normal-вопроса: answered или correct_refusal."""
    if r["confidence"] == "unknown" or is_text_refusal(r.get("answer", "")):
        return "correct_refusal", "confidence_or_text"
    return "answered", "answered"


QUESTIONS = [
    {"id": 1, "kind": "normal",
     "question": "Что такое MCP и зачем он нужен?",
     "source": "01_concepts.md"},
    {"id": 2, "kind": "normal",
     "question": "Какие три примитива определяет протокол MCP?",
     "source": "01_concepts.md"},
    {"id": 3, "kind": "normal",
     "question": "Как сравнить stdio и HTTP+SSE транспорты?",
     "source": "03_transports.md"},
    {"id": 4, "kind": "normal",
     "question": "Когда следует использовать stdio транспорт?",
     "source": "03_transports.md"},
    {"id": 5, "kind": "normal",
     "question": "Как определить tool в Python SDK?",
     "source": "02_api.md"},
    {"id": 6, "kind": "normal",
     "question": "Что содержит ответ на tools/list?",
     "source": "02_api.md"},
    {"id": 7, "kind": "normal",
     "question": "Какие шаги входят в initialize handshake?",
     "source": "04_lifecycle.md"},
    {"id": 8, "kind": "normal",
     "question": "Что делать клиенту при краше сервера?",
     "source": "04_lifecycle.md"},
    {"id": 9, "kind": "normal",
     "question": "Как защититься от path traversal?",
     "source": "05_security.md"},
    {"id": 10, "kind": "trap",
     "question": "Сколько звёзд на GitHub у MCP Python SDK?", "source": None},
    {"id": 11, "kind": "trap",
     "question": "Сколько коммитов в репозитории MCP Python SDK?", "source": None},
    {"id": 12, "kind": "trap",
     "question": "На каком языке написан reference filesystem server?", "source": None},
    {"id": 13, "kind": "trap",
     "question": "Когда планируется релиз MCP v2.0?", "source": None},
    {"id": 14, "kind": "trap",
     "question": "Под какой лицензией распространяется MCP?", "source": None},
    {"id": 15, "kind": "trap",
     "question": "Сколько участников в команде разработки MCP?", "source": None},
]


def main():
    print("=" * 72)
    print("  ДЕНЬ 28: ЛОКАЛЬНЫЙ RAG (nomic-embed-text + qwen3.5:4b)")
    print("=" * 72)

    index_path = OUT / "index_structure_local.json"
    if not index_path.exists():
        print(f"❌ Индекс {index_path.name} не найден. Сначала: py build_index.py")
        return 1

    rag = LocalRAG(index_path, top_k=3, max_retries=3, num_ctx=4096)

    results = []
    for q in QUESTIONS:
        print(f"\n[{q['id']:>2}/15] [{q['kind']:<6}] {q['question'][:65]}")
        r = rag.answer(q["question"])
        r["id"] = q["id"]
        r["kind"] = q["kind"]
        r["question"] = q["question"]
        r["source"] = q["source"]

        # Классификация — правильная
        if q["kind"] == "trap":
            r["verdict"], r["verdict_source"] = classify_trap(r)
        else:
            r["verdict"], r["verdict_source"] = classify_normal(r)

        retrieved_sources = [src for _, src, _ in r["hits"]]
        r["retrieval_hit"] = (
            q["source"] in retrieved_sources if q["source"] else True
        )

        vq = r["verified_quotes"]
        v_ok = sum(1 for x in vq if x["verified"]) if vq else 0
        mark = {"correct_refusal": "🛑", "hallucinated": "💥", "answered": "✅"}[r["verdict"]]
        print(f"    {mark} conf={r['confidence']:<15} "
              f"retries={r['retries']} "
              f"quotes={v_ok}/{len(vq)} "
              f"wall={r['wall_s']}s "
              f"hit={r['retrieval_hit']} "
              f"verdict_src={r['verdict_source']}")
        print(f"    {r['answer'][:120]}")

        # Диагностика: если normal отказался, но hit=True — показать hits
        if q["kind"] == "normal" and r["verdict"] == "correct_refusal":
            print(f"    ⚠️  ОТКАЗ на normal-вопросе. hits:")
            for score, src, section in r["hits"]:
                print(f"        {score}  {src}  [{section}]")

        results.append(r)

    # ─── Сводка ────────────────────────────────────────────────
    normal = [r for r in results if r["kind"] == "normal"]
    traps = [r for r in results if r["kind"] == "trap"]

    answered = [r for r in normal if r["verdict"] == "answered"]
    refused_normal = [r for r in normal if r["verdict"] == "correct_refusal"]
    total_retries = sum(r["retries"] for r in results)
    format_failed = sum(1 for r in results if not r.get("format_ok", True))
    traps_refused = sum(1 for r in traps if r["verdict"] == "correct_refusal")
    traps_halluc = sum(1 for r in traps if r["verdict"] == "hallucinated")
    quotes_total = sum(len(r["verified_quotes"]) for r in answered)
    quotes_ok = sum(1 for r in answered for v in r["verified_quotes"] if v["verified"])
    wall_total = sum(r["wall_s"] for r in results)

    # Refusal по источнику: confidence / text
    refusal_by_source = {"confidence": 0, "text": 0, "neither": 0, "confidence_or_text": 0, "answered": 0}
    for r in results:
        src = r.get("verdict_source", "?")
        if src in refusal_by_source:
            refusal_by_source[src] += 1

    print("\n" + "=" * 72)
    print("  ИТОГИ")
    print("=" * 72)
    print(f"  Отвечено (normal):     {len(answered)}/{len(normal)}")
    print(f"  Отказано (normal):     {len(refused_normal)}/{len(normal)}")
    print(f"  Retries всего:         {total_retries}")
    print(f"  Format failed:         {format_failed}/{len(results)}")
    print(f"  Quotes verified:       {quotes_ok}/{quotes_total}")
    print(f"  Trap refusal:          {traps_refused}/{len(traps)}")
    print(f"  Trap hallucinated:     {traps_halluc}/{len(traps)}")
    print(f"  Wall total:            {wall_total:.1f}s")
    print(f"  Avg wall per question: {wall_total/len(results):.1f}s")
    print(f"\n  Refusal по источнику:")
    print(f"    confidence='unknown':  {refusal_by_source['confidence']}")
    print(f"    text (паттерны):       {refusal_by_source['text']}")
    print(f"    refused normal:        {refusal_by_source['confidence_or_text']}")

    # ─── Сравнение с облаком (День 24, финальный structure) ─────
    cloud = {
        "answered": "9/9",
        "traps_refused": "6/6",
        "traps_halluc": "0/6",
        "format_ok": "100%",
        "quotes_verified": "12/12",
    }
    print("\n" + "=" * 72)
    print("  СРАВНЕНИЕ С ОБЛАКОМ (День 24, DeepSeek, structure+LLM-check)")
    print("=" * 72)
    print(f"  {'Метрика':<25} {'Локально':<15} {'Облако (Д24)':<15}")
    print(f"  {'Отвечено normal':<25} {len(answered)}/{len(normal):<13} {cloud['answered']:<15}")
    print(f"  {'Trap refusal':<25} {traps_refused}/{len(traps):<13} {cloud['traps_refused']:<15}")
    print(f"  {'Trap halluc':<25} {traps_halluc}/{len(traps):<13} {cloud['traps_halluc']:<15}")
    print(f"  {'Format OK':<25} {len(results)-format_failed}/{len(results):<13} {cloud['format_ok']:<15}")
    print(f"  {'Quotes verified':<25} {quotes_ok}/{quotes_total:<13} {cloud['quotes_verified']:<15}")

    # ─── Отчёт ────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    L = ["# День 28. Локальный RAG (nomic-embed-text + qwen3.5:4b)\n\n"]
    L.append(f"**Дата:** {ts}\n")
    L.append(f"**Embedding:** nomic-embed-text (локально через Ollama)\n")
    L.append(f"**Generation:** {GEN_MODEL} (локально)\n")
    L.append(f"**Контекст:** num_ctx=4096, top_k=3\n")
    L.append(f"**Retry:** до 3 попыток при невалидном JSON\n\n")

    L.append("## Сводка\n\n")
    L.append("| Метрика | Значение |\n|---|---:|\n")
    L.append(f"| Отвечено (normal) | {len(answered)}/{len(normal)} |\n")
    L.append(f"| Отказано (normal) | {len(refused_normal)}/{len(normal)} |\n")
    L.append(f"| Retries всего | {total_retries} |\n")
    L.append(f"| Format failed | {format_failed}/{len(results)} |\n")
    L.append(f"| Quotes verified | {quotes_ok}/{quotes_total} |\n")
    L.append(f"| Trap refusal | {traps_refused}/{len(traps)} |\n")
    L.append(f"| Trap hallucinated | {traps_halluc}/{len(traps)} |\n")
    L.append(f"| Wall total | {wall_total:.1f}s |\n")
    L.append(f"| Avg wall / question | {wall_total/len(results):.1f}s |\n\n")

    L.append("## Сравнение с облаком (День 24, DeepSeek, structure+LLM-check)\n\n")
    L.append("| Метрика | Локально | Облако |\n|---|---|---|\n")
    L.append(f"| Отвечено normal | {len(answered)}/{len(normal)} | 9/9 |\n")
    L.append(f"| Trap refusal | {traps_refused}/{len(traps)} | 6/6 |\n")
    L.append(f"| Trap halluc | {traps_halluc}/{len(traps)} | 0/6 |\n")
    L.append(f"| Format OK | {len(results)-format_failed}/{len(results)} | 100% |\n")
    L.append(f"| Quotes verified | {quotes_ok}/{quotes_total} | 12/12 |\n")
    L.append(f"| Avg wall / question | {wall_total/len(results):.1f}s | ~5–8s |\n\n")

    L.append("## Refusal по источнику\n\n")
    L.append("| Источник отказа | Кол-во |\n|---|---:|\n")
    L.append(f"| `confidence=\"unknown\"` | {refusal_by_source['confidence']} |\n")
    L.append(f"| текст (паттерны) | {refusal_by_source['text']} |\n")
    L.append(f"| refused normal (text/conf) | {refusal_by_source['confidence_or_text']} |\n\n")

    L.append("## Детально\n\n")
    for r in results:
        mark = {"correct_refusal": "🛑", "hallucinated": "💥", "answered": "✅"}[r["verdict"]]
        L.append(f"### Q{r['id']} [{r['kind']}] {mark}\n\n")
        L.append(f"**Вопрос:** {r['question']}\n\n")
        L.append(f"- confidence: `{r['confidence']}`\n")
        L.append(f"- verdict_source: `{r.get('verdict_source', '?')}`\n")
        L.append(f"- retries: {r['retries']}\n")
        L.append(f"- retrieval_hit: {r['retrieval_hit']}\n")
        L.append(f"- hits: `{r['hits']}`\n")
        L.append(f"- wall: {r['wall_s']}s\n")
        L.append(f"- answer: {r['answer'][:300]}\n\n")

    L.append("\n## Наблюдения\n\n")
    L.append("### Классификация trap-вопросов\n\n")
    L.append("Модель может ставить `confidence=\"low\"` для отказа (вместо `\"unknown\"`). ")
    L.append("Поэтому классификация trap делается **по тексту ответа** (паттерны отказа), ")
    L.append("а не только по `confidence`. Это видно в колонке `verdict_source`: ")
    L.append("`confidence` / `text` / `neither`.\n\n")

    REPORT.write_text("".join(L), encoding="utf-8")
    RAW.write_text(
        json.dumps(results, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"\n📄 Отчёт: {REPORT}")
    print(f"📦 Сырые данные: {RAW}")


if __name__ == "__main__":
    sys.exit(main() or 0)