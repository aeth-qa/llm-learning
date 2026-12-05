# reranker.py
import json
import re

from config import deepseek_client, DEEPSEEK_MODEL

THRESHOLD = 0.30
FENCE = "`" * 3


def threshold_filter(hits, threshold=THRESHOLD):
    """Оставляет только чанки с cosine-similarity >= threshold."""
    return [(s, c) for s, c in hits if s >= threshold]


RERANK_PROMPT = """Ты — реранкер RAG. Оцени релевантность каждого чанка вопросу.
Шкала: 0 = нерелевантен, 10 = прямо отвечает на вопрос.

ВОПРОС: {question}

ЧАНКИ:
{chunks_block}

Верни ТОЛЬКО JSON без markdown: {{"scores": [s1, s2, ..., sN]}}
Число оценок должно быть {n}.
"""


def llm_rerank(question, hits, top_k=3):
    """LLM оценивает релевантность всех hits сразу. Возвращает top_k."""
    if not hits:
        return []
    chunks_block = "\n\n".join(
        f"[{i}] (source={c.get('source','?')}, section={c.get('section','—')})\n"
        f"{c['text'][:500]}"
        for i, (_, c) in enumerate(hits)
    )
    prompt = RERANK_PROMPT.format(
        question=question, chunks_block=chunks_block, n=len(hits),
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
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        scores = data.get("scores", [])
        if len(scores) != len(hits):
            return hits[:top_k]
        ranked = sorted(zip(hits, scores), key=lambda x: -x[1])
        return [(float(sc) / 10.0, c) for (_, c), sc in ranked[:top_k]]
    except Exception:
        return hits[:top_k]