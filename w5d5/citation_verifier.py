# citation_verifier.py
import re


def _normalize(text):
    """Схлопывает пробелы и приводит к lower — для устойчивого поиска."""
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_quote(quote, chunks):
    """Ищет quote дословно (с нормализацией пробелов) в любом чанке.
    Возвращает chunk_id, где найдено, или None."""
    q_norm = _normalize(quote)
    if not q_norm or len(q_norm) < 10:
        return None
    for c in chunks:
        if q_norm in _normalize(c["text"]):
            return c["chunk_id"]
    return None


def verify_all(quotes, chunks):
    """[{quote, verified, chunk_id}]"""
    results = []
    for q in quotes:
        cid = verify_quote(q, chunks)
        results.append({"quote": q[:200], "verified": cid is not None,
                        "chunk_id": cid})
    return results


def stats(verified):
    total = len(verified)
    if total == 0:
        return {"total": 0, "verified": 0, "rate": 0.0}
    ok = sum(1 for v in verified if v["verified"])
    return {"total": total, "verified": ok, "rate": round(ok / total, 2)}