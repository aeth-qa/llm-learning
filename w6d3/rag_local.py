# rag_local.py
import json
import re
import time
import urllib.request

from embeddings_local import embed_one
from index_builder import load_index, search
from citation_verifier import verify_all

OLLAMA_URL = "http://localhost:11434"
GEN_MODEL = "qwen3.5:4b"
FENCE = "`" * 3

SYSTEM = (
    "Ты — ассистент по технической документации MCP. "
    "Отвечай кратко, только по предоставленному контексту. "
    "Всегда возвращай JSON со схемой: answer, sources, confidence."
)

ANSWER_PROMPT = """КОНТЕКСТ:
{context}

ВОПРОС: {question}

Верни ТОЛЬКО валидный JSON (без markdown, без текста вне JSON):
{{"answer": "краткий ответ по контексту", "sources": [{{"ref": 1, "quote": "дословная цитата 10+ символов из фрагмента [1]"}}], "confidence": "high"|"medium"|"low"|"unknown"}}

Правила:
1. answer — только факты из контекста.
2. quote — ДОСЛОВНЫЙ фрагмент из соответствующего чанка (10+ символов).
3. Если в контексте НЕТ ответа на вопрос — ОБЯЗАТЕЛЬНО используй:
   {{"answer": "В предоставленном контексте нет ответа на этот вопрос.", "sources": [], "confidence": "unknown"}}
4. confidence="low" используй ТОЛЬКО когда ответ есть, но он неполный/неуверенный.
   НЕ используй "low" для отказа — для отказа только "unknown".
5. Если confidence != "unknown" — sources должен содержать минимум 1 элемент с quote.
"""


def ollama_generate(prompt, system=None, num_ctx=None):
    body = {
        "model": GEN_MODEL,
        "prompt": prompt,
        "stream": False,
        "think": False,
    }
    if system:
        body["system"] = system
    if num_ctx:
        body["options"] = {"num_ctx": num_ctx}
    req = urllib.request.Request(
        f"{OLLAMA_URL}/api/generate",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as resp:
        r = json.loads(resp.read().decode("utf-8"))
    return {
        "text": r.get("response", ""),
        "wall_s": round(time.time() - t0, 2),
        "eval_count": r.get("eval_count", 0),
        "eval_duration_ns": r.get("eval_duration", 0),
        "load_duration_ns": r.get("load_duration", 0),
    }


def _extract_json(raw):
    """Пытается вытащить JSON из ответа модели."""
    raw = raw.strip()
    if raw.startswith(FENCE):
        raw = re.sub(r"^```(?:json)?\s*", "", raw)
        raw = re.sub(r"\s*```$", "", raw)
    # Иногда модель добавляет текст до/после JSON — ищем по скобкам
    if not raw.startswith("{"):
        first = raw.find("{")
        last = raw.rfind("}")
        if first != -1 and last != -1 and last > first:
            raw = raw[first:last + 1]
    return json.loads(raw)


class LocalRAG:
    def __init__(self, index_path, top_k=3, max_retries=3, num_ctx=4096):
        self.chunks, self.matrix, self.meta = load_index(index_path)
        self.top_k = top_k
        self.max_retries = max_retries
        self.num_ctx = num_ctx

    def retrieve(self, question):
        q_vec = embed_one(question)
        return search(q_vec, self.matrix, self.chunks, top_k=self.top_k)

    def answer(self, question):
        hits = self.retrieve(question)
        if not hits:
            return self._fallback("no_hits", 0, 0.0, 0)

        context = "\n\n".join(
            f"[{i}] source={c.get('source','?')} section={c.get('section','—')}\n{c['text']}"
            for i, (_, c) in enumerate(hits, 1)
        )

        prompt = ANSWER_PROMPT.format(context=context, question=question)
        total_wall = 0.0
        total_eval = 0
        last_err = None

        for attempt in range(1, self.max_retries + 1):
            r = ollama_generate(prompt, system=SYSTEM, num_ctx=self.num_ctx)
            total_wall += r["wall_s"]
            total_eval += r["eval_count"]

            try:
                data = _extract_json(r["text"])
                if not all(k in data for k in ("answer", "sources", "confidence")):
                    raise KeyError("отсутствуют поля answer/sources/confidence")
                sources = data.get("sources", []) or []
                quotes = [s.get("quote", "") for s in sources if s.get("quote")]
                verified = verify_all(quotes, self.chunks)
                return {
                    "answer": data["answer"],
                    "confidence": data.get("confidence", "unknown"),
                    "sources": sources,
                    "verified_quotes": verified,
                    "hits": [(round(s, 3), c.get("source"), c.get("section", ""))
                             for s, c in hits],
                    "wall_s": round(total_wall, 2),
                    "eval_count": total_eval,
                    "retries": attempt - 1,
                    "format_ok": True,
                }
            except (json.JSONDecodeError, KeyError, ValueError) as e:
                last_err = str(e)[:120]
                if attempt < self.max_retries:
                    prompt = ANSWER_PROMPT.format(
                        context=context, question=question
                    ) + (
                        f"\n\nВНИМАНИЕ: предыдущий ответ не распарсен как JSON: "
                        f"{last_err}. Верни ТОЛЬКО валидный JSON, без пояснений и без markdown."
                    )

        return {
            "answer": "(format_failed)",
            "confidence": "format_failed",
            "sources": [],
            "verified_quotes": [],
            "hits": [(round(s, 3), c.get("source"), c.get("section", ""))
                     for s, c in hits],
            "wall_s": round(total_wall, 2),
            "eval_count": total_eval,
            "retries": self.max_retries - 1,
            "format_ok": False,
            "format_error": last_err,
        }

    def _fallback(self, reason, retries, wall, eval_count):
        return {
            "answer": "В документации нет ответа.",
            "confidence": "unknown",
            "sources": [],
            "verified_quotes": [],
            "hits": [],
            "wall_s": wall,
            "eval_count": eval_count,
            "retries": retries,
            "format_ok": True,
            "fallback": reason,
        }