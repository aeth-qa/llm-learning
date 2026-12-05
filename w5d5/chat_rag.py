# chat_rag.py
import json
import re

from config import deepseek_client, DEEPSEEK_MODEL
from rag_v3 import RAGv3
from citation_verifier import verify_all

FENCE = "`" * 3
RRF_K = 60

SYSTEM_PROMPT = """Ты — ассистент по технической документации MCP.
Отвечай на вопросы пользователя, опираясь ТОЛЬКО на предоставленный контекст.
Если в контексте нет ответа — верни confidence='unknown'.
Всегда указывай источники (source и section) и цитаты из контекста.
"""

ANSWER_PROMPT = """{task_context}

КОНТЕКСТ ИЗ ДОКУМЕНТАЦИИ:

{context}

ВОПРОС: {question}

Верни ТОЛЬКО валидный JSON (без markdown):
{{
  "answer": "ответ на вопрос по контексту",
  "sources": [{{"ref": 1, "quote": "дословная цитата 10+ символов из фрагмента [1]"}}],
  "confidence": "high" | "medium" | "low" | "unknown"
}}

Правила:
1. answer — только факты из контекста.
2. quote — ДОСЛОВНЫЙ фрагмент из соответствующего чанка.
3. Если ответа нет — {{"answer": "В документации нет ответа.", "sources": [], "confidence": "unknown"}}
"""


class ChatRAG:
    def __init__(self, index_path, top_k=3, sim_threshold=0.15,
                 use_llm_check=True):
        self.rag = RAGv3(index_path, top_k=top_k,
                         sim_threshold=sim_threshold,
                         use_llm_check=use_llm_check)

    # ─── RRF-объединение raw + recon ────────────────────────────
    def _rrf_combine(self, raw_hits, rec_hits, top_k=3, k=RRF_K):
        scores = {}
        chunks_by_id = {}
        for rank, (_, c) in enumerate(raw_hits, 1):
            cid = c["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
            chunks_by_id[cid] = c
        for rank, (_, c) in enumerate(rec_hits, 1):
            cid = c["chunk_id"]
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
            chunks_by_id[cid] = c
        ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
        return [(score, chunks_by_id[cid]) for cid, score in ranked]

    def retrieve_both(self, raw_q, reconstructed_q):
        raw_hits = self.rag.retrieve(raw_q)
        rec_hits = self.rag.retrieve(reconstructed_q)
        combined = self._rrf_combine(raw_hits, rec_hits, top_k=self.rag.top_k)
        return {
            "raw_sources": [c.get("source") for _, c in raw_hits],
            "rec_sources": [c.get("source") for _, c in rec_hits],
            "combined_sources": [c.get("source") for _, c in combined],
            "raw_top1_sim": round(raw_hits[0][0], 3) if raw_hits else 0.0,
            "rec_top1_sim": round(rec_hits[0][0], 3) if rec_hits else 0.0,
            "raw_hits": raw_hits,
            "rec_hits": rec_hits,
            "combined_hits": combined,
        }

    # ─── Ответ с combined retrieval ─────────────────────────────
    def answer(self, raw_q, reconstructed_q, task_summary):
        comp = self.retrieve_both(raw_q, reconstructed_q)
        hits = comp["combined_hits"]

        if not hits:
            return self._refuse("no_hits")

        # similarity для порога: max из raw и recon (RRF-скор — не cosine)
        all_sims = ([s for s, _ in comp["raw_hits"]]
                    + [s for s, _ in comp["rec_hits"]])
        max_sim = max(all_sims) if all_sims else 0.0

        if max_sim < self.rag.sim_threshold:
            return self._refuse(f"low_sim ({max_sim:.2f})")

        context = "\n\n".join(
            f"[{i}] source={c.get('source','?')} section={c.get('section','—')}\n{c['text']}"
            for i, (_, c) in enumerate(hits, 1)
        )

        # LLM-check — но мягче: если max_sim высокий, пропускаем
        if self.rag.use_llm_check:
            has_answer, check_reason = self.rag._has_answer_in_context(
                reconstructed_q, context
            )
            if not has_answer and max_sim < 0.35:
                return self._refuse(
                    f"llm_check: no_answer ({check_reason[:80]})"
                )

        task_block = ""
        if task_summary and task_summary != "(память пуста)":
            task_block = f"[КОНТЕКСТ ЗАДАЧИ]\n{task_summary}\n"

        prompt = ANSWER_PROMPT.format(
            task_context=task_block, context=context, question=reconstructed_q,
        )
        try:
            resp = deepseek_client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.0, max_tokens=600,
            )
            raw = resp.choices[0].message.content.strip()
            if raw.startswith(FENCE):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            data = json.loads(raw)
        except Exception as e:
            return self._refuse(f"parse_error: {type(e).__name__}")

        sources = data.get("sources", []) or []
        quotes = [s.get("quote", "") for s in sources if s.get("quote")]
        verified = verify_all(quotes, self.rag.chunks)

        resolved = []
        for i, _ in enumerate(sources):
            if i < len(verified) and verified[i]["chunk_id"]:
                cid = verified[i]["chunk_id"]
                for c in hits:
                    if c[1]["chunk_id"] == cid:
                        resolved.append({
                            "source": c[1].get("source"),
                            "section": c[1].get("section", ""),
                            "verified": True,
                        })
                        break

        return {
            "answer": data.get("answer", ""),
            "confidence": data.get("confidence", "unknown"),
            "sources": resolved,
            "quotes": verified,
            "max_similarity": round(max_sim, 3),
            "fallback": None,
        }

    def _refuse(self, reason):
        return {
            "answer": "В документации нет ответа. Уточните вопрос.",
            "confidence": "unknown",
            "sources": [],
            "quotes": [],
            "max_similarity": 0.0,
            "fallback": reason,
        }