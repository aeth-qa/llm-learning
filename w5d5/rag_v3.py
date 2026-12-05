# rag_v3.py
import json
import re

from config import deepseek_client, DEEPSEEK_MODEL
from embeddings import embed_one
from index_builder import load_index, search
from citation_verifier import verify_all

FENCE = "`" * 3
SIM_THRESHOLD = 0.45

SYSTEM_PROMPT = (
    "Ты — ассистент по технической документации MCP. "
    "Отвечай ТОЛЬКО на основе предоставленного контекста. "
    "Если в контексте нет ответа — верни confidence='unknown'."
)

ANSWER_PROMPT = """КОНТЕКСТ ИЗ ДОКУМЕНТАЦИИ (нумерованные фрагменты):

{context}

ВОПРОС: {question}

Верни ТОЛЬКО валидный JSON (без markdown), строго по схеме:
{{
  "answer": "краткий ответ на вопрос, только на основе контекста",
  "sources": [
    {{"ref": 1, "quote": "точная дословная цитата из фрагмента [1]"}}
  ],
  "confidence": "high" | "medium" | "low" | "unknown"
}}

ПРАВИЛА:
1. answer — только факты из контекста, без домыслов.
2. sources — минимум 1 элемент, если confidence != "unknown".
   В quote — ДОСЛОВНЫЙ фрагмент (10+ символов подряд) из соответствующего чанка.
   Не перефразируй, копируй как есть.
3. Если в контексте НЕТ ответа — верни:
   {{"answer": "В документации нет ответа на этот вопрос.",
     "sources": [], "confidence": "unknown"}}
4. Не выдумывай имена, числа, версии, которых нет в контексте.
"""

HAS_ANSWER_PROMPT = """Есть ли в предоставленном контексте информация, чтобы ответить на вопрос?

ВОПРОС: {question}

КОНТЕКСТ:
{context}

Ответь ТОЛЬКО JSON без markdown:
{{"has_answer": true|false, "reason": "кратко"}}

Правила:
- true — только если в контексте есть КОНКРЕТНЫЙ ответ (факт, число, шаг, определение)
- false — если контекст про смежную тему, но конкретного ответа нет
- Будь строг: «тема похожа» — не считается ответом
"""

SEMANTIC_JUDGE = """Проверь, соответствует ли смысл ответа цитатам.

ОТВЕТ: {answer}
ЦИТАТЫ:
{quotes}

Верни ТОЛЬКО JSON: {{"aligned": true|false, "reason": "кратко"}}
"""


class RAGv3:
    def __init__(self, index_path, top_k=3, sim_threshold=SIM_THRESHOLD,
                 use_llm_check=False):
        self.chunks, self.matrix, self.meta = load_index(index_path)
        self.top_k = top_k
        self.sim_threshold = sim_threshold
        self.use_llm_check = use_llm_check
        self.llm_check_calls = 0

    def retrieve(self, question):
        q_vec = embed_one(question)
        return search(q_vec, self.matrix, self.chunks, top_k=self.top_k)

    def _has_answer_in_context(self, question, context):
        """LLM-проверка: есть ли в контексте конкретный ответ."""
        self.llm_check_calls += 1
        try:
            resp = deepseek_client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[{"role": "user", "content": HAS_ANSWER_PROMPT.format(
                    question=question, context=context,
                )}],
                temperature=0.0, max_tokens=150,
            )
            raw = resp.choices[0].message.content.strip()
            if raw.startswith(FENCE):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            data = json.loads(raw)
            return bool(data.get("has_answer")), data.get("reason", "")
        except Exception as e:
            return True, f"check_error: {type(e).__name__}"

    def answer(self, question):
        hits = self.retrieve(question)

        # ─── Уровень 1: threshold fallback (код) ────────────────
        if not hits:
            return self._refuse(question, hits, reason="no_hits")
        max_sim = max(s for s, _ in hits)
        if max_sim < self.sim_threshold:
            return self._refuse(
                question, hits,
                reason=f"low_sim ({max_sim:.2f} < {self.sim_threshold})"
            )

        context = "\n\n".join(
            f"[{i}] source={c.get('source','?')} section={c.get('section','—')}\n{c['text']}"
            for i, (_, c) in enumerate(hits, 1)
        )

        # ─── Уровень 2: LLM-check «есть ли ответ в контексте» ───
        llm_check_used = False
        if self.use_llm_check:
            has_answer, check_reason = self._has_answer_in_context(question, context)
            llm_check_used = True
            if not has_answer:
                return self._refuse(
                    question, hits,
                    reason=f"llm_check: no_answer ({check_reason[:80]})",
                    llm_check_used=True,
                )

        # ─── Уровень 3: генерация со структурированным ответом ──
        prompt = ANSWER_PROMPT.format(context=context, question=question)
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
            return self._refuse(question, hits,
                                reason=f"parse_error: {type(e).__name__}")

        sources = data.get("sources", []) or []
        quotes = [s.get("quote", "") for s in sources if s.get("quote")]
        confidence = data.get("confidence", "unknown")

        verified = verify_all(quotes, self.chunks)

        resolved_sources = []
        for i, s in enumerate(sources):
            if i < len(verified) and verified[i]["chunk_id"]:
                cid = verified[i]["chunk_id"]
                for c in hits:
                    if c[1]["chunk_id"] == cid:
                        resolved_sources.append({
                            "source": c[1].get("source"),
                            "section": c[1].get("section", ""),
                            "chunk_id": cid,
                        })
                        break

        return {
            "question": question,
            "answer": data.get("answer", "").strip(),
            "confidence": confidence,
            "sources": resolved_sources,
            "quotes_raw": quotes,
            "verified_quotes": verified,
            "hits": [(s, c.get("source"), c.get("section", ""), c.get("chunk_id"))
                     for s, c in hits],
            "fallback_reason": None,
            "llm_check_used": llm_check_used,
            "max_similarity": round(max_sim, 3),
        }

    def _refuse(self, question, hits, reason, llm_check_used=False):
        return {
            "question": question,
            "answer": "В документации нет ответа на этот вопрос. Уточните формулировку.",
            "confidence": "unknown",
            "sources": [],
            "quotes_raw": [],
            "verified_quotes": [],
            "hits": [(s, c.get("source"), c.get("section", ""), c.get("chunk_id"))
                     for s, c in hits],
            "fallback_reason": reason,
            "llm_check_used": llm_check_used,
            "max_similarity": round(max(s for s, _ in hits), 3) if hits else 0.0,
        }


def judge_semantic(answer, quotes):
    if not quotes:
        return {"aligned": False, "reason": "нет цитат"}
    prompt = SEMANTIC_JUDGE.format(
        answer=answer[:800],
        quotes="\n".join(f"- {q[:300]}" for q in quotes[:5]),
    )
    try:
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0, max_tokens=150,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith(FENCE):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        return json.loads(raw)
    except Exception:
        return {"aligned": False, "reason": "judge_error"}