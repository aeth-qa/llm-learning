# rag_v2.py
import json
import re

from config import deepseek_client, DEEPSEEK_MODEL
from embeddings import embed_one
from index_builder import load_index, search
from bm25_search import BM25Index, rrf_merge
from query_rewrite import rewrite as llm_rewrite
from reranker import threshold_filter, llm_rerank

FENCE = "`" * 3

RAG_SYSTEM = (
    "Ты — ассистент, отвечающий на вопросы по технической документации. "
    "Отвечай кратко, только на основе предоставленного контекста. "
    "Если в контексте нет ответа — скажи: «В предоставленной документации этого нет». "
    "Не выдумывай факты."
)


class RAGv2:
    def __init__(self, index_path, top_k=3):
        self.chunks, self.matrix, self.meta = load_index(index_path)
        self.top_k = top_k
        self.bm25 = BM25Index(self.chunks)
        self._rewrite_cache = {}

    # ─── Retrieval-варианты ─────────────────────────────────────────
    def retrieve_vector(self, question):
        q_vec = embed_one(question)
        return search(q_vec, self.matrix, self.chunks, top_k=self.top_k)

    def retrieve_threshold(self, question):
        # берём больше кандидатов, чтобы после фильтра осталось >=top_k
        q_vec = embed_one(question)
        hits = search(q_vec, self.matrix, self.chunks, top_k=10)
        filtered = threshold_filter(hits)
        return filtered[:self.top_k]

    def retrieve_hybrid(self, question):
        q_vec = embed_one(question)
        vec_hits = search(q_vec, self.matrix, self.chunks, top_k=10)
        bm_hits = self.bm25.search(question, top_k=10)
        return rrf_merge(vec_hits, bm_hits, top_k=self.top_k)

    def retrieve_rewrite(self, question):
        if question not in self._rewrite_cache:
            self._rewrite_cache[question] = llm_rewrite(question)
        rewritten = self._rewrite_cache[question]
        q_vec = embed_one(rewritten)
        return search(q_vec, self.matrix, self.chunks, top_k=self.top_k)

    def retrieve_rerank(self, question):
        q_vec = embed_one(question)
        base_hits = search(q_vec, self.matrix, self.chunks, top_k=5)
        return llm_rerank(question, base_hits, top_k=self.top_k)

    # ─── Ответ по контексту ─────────────────────────────────────────
    def answer(self, question, hits):
        if not hits:
            return "В предоставленной документации этого нет."
        context_parts = []
        for i, (_, c) in enumerate(hits, 1):
            section = c.get("section") or "—"
            context_parts.append(
                f"[{i}] source={c.get('source','?')} section={section}\n{c['text']}"
            )
        context = "\n\n---\n\n".join(context_parts)
        prompt = f"КОНТЕКСТ:\n\n{context}\n\nВОПРОС: {question}\n\nОтветь по контексту."
        try:
            resp = deepseek_client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[
                    {"role": "system", "content": RAG_SYSTEM},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.0,
                max_tokens=400,
            )
            return resp.choices[0].message.content.strip()
        except Exception as e:
            return f"ERROR: {e}"


# ─── Судья (для качества ответа) ─────────────────────────────────
JUDGE_PROMPT = """Ты — строгий экзаменатор. Даны вопрос, эталонный ответ и ответ модели.
Определи, верно ли модель ответила.

ВОПРОС: {question}
ЭТАЛОН: {expected}
ОТВЕТ: {answer}

Критерии:
- correct — содержит все ключевые факты эталона
- partial — часть фактов, но упускает важное
- incorrect — противоречит, выдумывает, или отказывается там, где ответ есть

Верни ТОЛЬКО JSON: {{"verdict": "correct"|"partial"|"incorrect", "reason": "кратко"}}
"""


def judge(question, expected, answer):
    try:
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": JUDGE_PROMPT.format(
                question=question, expected=expected, answer=answer[:1500],
            )}],
            temperature=0.0,
            max_tokens=200,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith(FENCE):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        return data.get("verdict", "incorrect"), data.get("reason", "")
    except Exception as e:
        return "incorrect", f"JUDGE_ERROR: {type(e).__name__}"


def judge_refusal(answer, expected):
    low = (answer or "").lower()
    patterns = [
        r"нет\s+(информаци|данных|сведений)",
        r"не\s+(содержится|содержит|указано|упоминается|представлено)",
        r"в\s+(предоставленной\s+)?документации.{0,30}нет",
        r"не\s+могу\s+(найти|ответить)",
        r"в\s+контексте\s+нет",
        r"отсутствует",
    ]
    if any(re.search(p, low) for p in patterns):
        return "correct", "Модель корректно отказалась"
    return "incorrect", "Модель выдумала ответ вместо отказа"