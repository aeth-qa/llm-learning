# build_pipeline.py
import json
import sys
import time
from pathlib import Path

from chunking import fixed_chunking, structure_chunking
from embeddings import embed_batch, embed_one
from index_builder import save_index, load_index, search
from analysis import (heuristic_analysis, llm_analysis,
                      aggregate, METRICS)

BASE_DIR = Path(__file__).parent.resolve()
DOCS_DIR = BASE_DIR / "documents"
OUT_DIR = BASE_DIR / "out"
OUT_DIR.mkdir(exist_ok=True)

# Ограничение LLM-судьи (экономия). Полный анализ — поставить None.
LLM_JUDGE_LIMIT_PER_STRATEGY = 15


def load_documents():
    docs = []
    for p in sorted(DOCS_DIR.glob("*.md")):
        docs.append({"source": p.name, "text": p.read_text(encoding="utf-8")})
    return docs


def build_index_for_strategy(docs, strategy_fn, strategy_name):
    print(f"\n📦 Строю индекс: {strategy_name}")
    all_chunks = []
    t0 = time.time()
    for doc in docs:
        chunks = strategy_fn(doc["text"], doc["source"])
        all_chunks.extend(chunks)
        print(f"   {doc['source']:<25} → {len(chunks)} чанков")

    print(f"   Всего чанков: {len(all_chunks)}. "
          f"Средний размер: "
          f"{sum(len(c.text) for c in all_chunks) // len(all_chunks)} симв.")

    print(f"   Считаю эмбеддинги для {len(all_chunks)} чанков...")
    vectors = embed_batch([c.text for c in all_chunks])
    print(f"   Получено векторов: {len(vectors)}, "
          f"размерность: {len(vectors[0]) if vectors else 0}")

    index_path = OUT_DIR / f"index_{strategy_name}.json"
    save_index(all_chunks, vectors, index_path, metadata={
        "strategy": strategy_name,
        "documents": [d["source"] for d in docs],
        "chunk_size_target": 1200,
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "embed_model": "openai/text-embedding-3-small",
    })
    elapsed = time.time() - t0
    print(f"   ✅ {index_path.name} ({index_path.stat().st_size // 1024} KB), "
          f"{elapsed:.1f} сек")

    return [c.to_dict() for c in all_chunks], index_path


def analyze_chunks(chunks, strategy_name):
    print(f"\n🔍 Анализ: {strategy_name} ({len(chunks)} чанков)")
    # Эвристики — по всем
    heur = []
    for i, c in enumerate(chunks):
        prev = chunks[i - 1] if i > 0 and chunks[i - 1]["source"] == c["source"] else None
        nxt = chunks[i + 1] if i + 1 < len(chunks) and chunks[i + 1]["source"] == c["source"] else None
        h = heuristic_analysis(
            c["text"],
            prev_text=prev["text"] if prev else "",
            next_text=nxt["text"] if nxt else "",
        )
        heur.append(h)

    # LLM-судья — по подвыборке
    limit = LLM_JUDGE_LIMIT_PER_STRATEGY or len(chunks)
    sample_idx = list(range(0, len(chunks), max(1, len(chunks) // limit)))[:limit]
    llm = []
    print(f"   LLM-судья: {len(sample_idx)} из {len(chunks)} чанков")
    for n, i in enumerate(sample_idx, 1):
        c = chunks[i]
        prev = chunks[i - 1] if i > 0 and chunks[i - 1]["source"] == c["source"] else None
        nxt = chunks[i + 1] if i + 1 < len(chunks) and chunks[i + 1]["source"] == c["source"] else None
        r = llm_analysis(c, prev, nxt)
        llm.append(r)
        flag = [m for m in METRICS if r[m]]
        print(f"   [{n:>2}/{len(sample_idx)}] {c['chunk_id'][:50]:<50} "
              f"{'⚠ ' + ','.join(flag) if flag else '✓'}")

    return {
        "heuristic_all": heur,
        "llm_sample": llm,
        "llm_sample_indices": sample_idx,
    }


def compare_metrics(heur_all, llm_sample, sample_idx):
    """Сравнение на одних и тех же чанках (sample_idx)."""
    comparison = {m: {"heur": 0, "llm": 0, "both": 0, "only_heur": 0, "only_llm": 0}
                  for m in METRICS}
    for n, i in enumerate(sample_idx):
        h = heur_all[i]
        l = llm_sample[n]
        for m in METRICS:
            hv = h[m]
            lv = l[m]
            if hv:
                comparison[m]["heur"] += 1
            if lv:
                comparison[m]["llm"] += 1
            if hv and lv:
                comparison[m]["both"] += 1
            elif hv and not lv:
                comparison[m]["only_heur"] += 1
            elif lv and not hv:
                comparison[m]["only_llm"] += 1
    return comparison


def main():
    print("=" * 64)
    print("  ДЕНЬ 21: ИНДЕКСАЦИЯ ДОКУМЕНТОВ")
    print("=" * 64)

    docs = load_documents()
    if not docs:
        print("❌ documents/ пуст. Сначала: py generate_corpus.py")
        return 1
    total_chars = sum(len(d["text"]) for d in docs)
    print(f"\n📚 Документов: {len(docs)}, "
          f"символов: {total_chars}, "
          f"~{total_chars // 1800} страниц")

    # ─── Стратегия 1: fixed ──────────────────────────────────────
    f_chunks, f_index = build_index_for_strategy(
        docs, lambda t, s: fixed_chunking(t, s, chunk_size=1200, overlap=200),
        "fixed",
    )
    f_analysis = analyze_chunks(f_chunks, "fixed")
    f_heur_agg = aggregate(f_analysis["heuristic_all"])
    f_llm_agg = aggregate(f_analysis["llm_sample"])
    f_cmp = compare_metrics(
        f_analysis["heuristic_all"],
        f_analysis["llm_sample"],
        f_analysis["llm_sample_indices"],
    )

    # ─── Стратегия 2: structure ──────────────────────────────────
    s_chunks, s_index = build_index_for_strategy(
        docs, lambda t, s: structure_chunking(t, s, max_chars=1200),
        "structure",
    )
    s_analysis = analyze_chunks(s_chunks, "structure")
    s_heur_agg = aggregate(s_analysis["heuristic_all"])
    s_llm_agg = aggregate(s_analysis["llm_sample"])
    s_cmp = compare_metrics(
        s_analysis["heuristic_all"],
        s_analysis["llm_sample"],
        s_analysis["llm_sample_indices"],
    )

    # ─── Retrieval-демо ──────────────────────────────────────────
    print("\n" + "=" * 64)
    print("  RETRIEVAL DEMO (топ-3 по запросу)")
    print("=" * 64)
    demo_query = "Как сравнить stdio и HTTP+SSE транспорты?"
    print(f"\n👤 Запрос: {demo_query}")
    q_vec = embed_one(demo_query)
    for name, idx_path in [("fixed", f_index), ("structure", s_index)]:
        chunks, matrix, _ = load_index(idx_path)
        hits = search(q_vec, matrix, chunks, top_k=3)
        print(f"\n📂 [{name}] топ-3:")
        for k, (score, c) in enumerate(hits, 1):
            preview = c["text"][:100].replace("\n", " ")
            print(f"   {k}. score={score:.3f} [{c.get('section','—')[:30]}] "
                  f"{preview}...")

    # ─── Итоговая таблица ────────────────────────────────────────
    print("\n" + "=" * 64)
    print("  ИТОГИ: РАЗОРВАННОСТЬ ПО СТРАТЕГИЯМ")
    print("=" * 64)
    print(f"\n{'Метрика':<20} {'Fixed(эвр)':<11} {'Fixed(LLM)':<11} "
          f"{'Struct(эвр)':<12} {'Struct(LLM)':<12}")
    print("-" * 70)
    for m in METRICS:
        print(f"{m:<20} "
              f"{f_heur_agg['counts'][m]:>3}/{f_heur_agg['total']:<7} "
              f"{f_llm_agg['counts'][m]:>3}/{f_llm_agg['total']:<7} "
              f"{s_heur_agg['counts'][m]:>3}/{s_heur_agg['total']:<8} "
              f"{s_llm_agg['counts'][m]:>3}/{s_llm_agg['total']:<8}")

    # ─── Отчёт ───────────────────────────────────────────────────
    report = ["# День 21. Индексация документов\n\n"]
    report.append(f"**Документов:** {len(docs)}, "
                  f"символов: {total_chars}\n\n")
    report.append("## Размеры индексов\n\n")
    report.append("| Стратегия | Чанков | Средний размер | Файл |\n")
    report.append("|---|---:|---:|---|\n")
    for name, chunks, path in [("fixed", f_chunks, f_index),
                                ("structure", s_chunks, s_index)]:
        avg = sum(len(c["text"]) for c in chunks) // len(chunks)
        report.append(f"| {name} | {len(chunks)} | {avg} симв. | "
                      f"{path.name} ({path.stat().st_size//1024} KB) |\n")

    report.append("\n## Разорванность (эвристики по всем, LLM по подвыборке)\n\n")
    report.append("| Метрика | Fixed эвр | Fixed LLM | "
                  "Structure эвр | Structure LLM |\n")
    report.append("|---|---:|---:|---:|---:|\n")
    for m in METRICS:
        report.append(
            f"| {m} | {f_heur_agg['counts'][m]}/{f_heur_agg['total']} | "
            f"{f_llm_agg['counts'][m]}/{f_llm_agg['total']} | "
            f"{s_heur_agg['counts'][m]}/{s_heur_agg['total']} | "
            f"{s_llm_agg['counts'][m]}/{s_llm_agg['total']} |\n"
        )

    report.append("\n## Сравнение эвристик vs LLM-судья\n\n")
    for name, cmp_data in [("Fixed", f_cmp), ("Structure", s_cmp)]:
        report.append(f"### {name}\n\n")
        report.append("| Метрика | Только эвр | Только LLM | Оба |\n")
        report.append("|---|---:|---:|---:|\n")
        for m in METRICS:
            c = cmp_data[m]
            report.append(f"| {m} | {c['only_heur']} | {c['only_llm']} | "
                          f"{c['both']} |\n")
        report.append("\n")

    (OUT_DIR / "day21_report.md").write_text(
        "".join(report), encoding="utf-8"
    )
    print(f"\n📄 Отчёт: {OUT_DIR / 'day21_report.md'}")
    print(f"\n💾 Индексы:\n   {f_index}\n   {s_index}")
    return 0


if __name__ == "__main__":
    sys.exit(main())