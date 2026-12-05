# rag.py
from config import deepseek_client, DEEPSEEK_MODEL
from embeddings import embed_one
from index_builder import load_index, search

RAG_SYSTEM = (
    "Ты — ассистент, отвечающий на вопросы по технической документации. "
    "Отвечай кратко, только на основе предоставленного контекста. "
    "Если в контексте нет ответа — скажи: «В предоставленной документации этого нет». "
    "Не выдумывай факты, которых нет в контексте."
)

NO_RAG_SYSTEM = (
    "Ты — полезный ассистент. Отвечай кратко. "
    "Если не знаешь ответа — так и скажи."
)


class RAG:
    def __init__(self, index_path, top_k=3):
        self.chunks, self.matrix, self.meta = load_index(index_path)
        self.top_k = top_k
        self.index_path = index_path

    def retrieve(self, question):
        q_vec = embed_one(question)
        return search(q_vec, self.matrix, self.chunks, top_k=self.top_k)

    def answer_with_rag(self, question):
        hits = self.retrieve(question)
        context_parts = []
        for i, (score, c) in enumerate(hits, 1):
            section = c.get("section") or "—"
            header = f"[{i}] source={c.get('source','?')} section={section} score={score:.3f}"
            context_parts.append(f"{header}\n{c['text']}")
        context = "\n\n---\n\n".join(context_parts)

        prompt = (
            f"КОНТЕКСТ ИЗ ДОКУМЕНТАЦИИ:\n\n{context}\n\n"
            f"ВОПРОС: {question}\n\n"
            f"Ответь на вопрос, опираясь только на контекст выше."
        )
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": RAG_SYSTEM},
                {"role": "user", "content": prompt},
            ],
            temperature=0.0,
            max_tokens=400,
        )
        return resp.choices[0].message.content.strip(), hits

    def answer_without_rag(self, question):
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[
                {"role": "system", "content": NO_RAG_SYSTEM},
                {"role": "user", "content": question},
            ],
            temperature=0.0,
            max_tokens=400,
        )
        return resp.choices[0].message.content.strip()