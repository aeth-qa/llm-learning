# bm25_search.py
import re
from rank_bm25 import BM25Okapi

RRF_K = 60


def tokenize(text):
    """Простая токенизация: lowercase, только буквы/цифры."""
    return re.findall(r"\w+", text.lower())


class BM25Index:
    def __init__(self, chunks):
        self.chunks = chunks
        self.corpus_tokens = [tokenize(c["text"]) for c in chunks]
        self.bm25 = BM25Okapi(self.corpus_tokens)

    def search(self, query, top_k=3):
        q_tokens = tokenize(query)
        if not q_tokens:
            return []
        scores = self.bm25.get_scores(q_tokens)
        idx_sorted = sorted(range(len(scores)), key=lambda i: -scores[i])[:top_k]
        return [(float(scores[i]), self.chunks[i]) for i in idx_sorted]


def rrf_merge(vector_hits, bm25_hits, top_k=3, k=RRF_K):
    """Reciprocal Rank Fusion: объединяет два ранжированных списка."""
    scores = {}
    chunks_by_id = {}
    for rank, (_, chunk) in enumerate(vector_hits, start=1):
        cid = chunk["chunk_id"]
        scores[cid] = scores.get(cid, 0) + 1.0 / (k + rank)
        chunks_by_id[cid] = chunk
    for rank, (_, chunk) in enumerate(bm25_hits, start=1):
        cid = chunk["chunk_id"]
        scores[cid] = scores.get(cid, 0) + 1.0 / (k + rank)
        chunks_by_id[cid] = chunk
    ranked = sorted(scores.items(), key=lambda x: -x[1])[:top_k]
    return [(score, chunks_by_id[cid]) for cid, score in ranked]