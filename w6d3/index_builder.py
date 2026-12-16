# index_builder.py
import json
import math
from pathlib import Path

import numpy as np


def save_index(chunks, vectors, path, metadata=None):
    """Сохраняет JSON: {metadata, chunks: [{chunk..., vector}]}."""
    if len(chunks) != len(vectors):
        raise ValueError(f"chunks={len(chunks)} != vectors={len(vectors)}")
    payload = {
        "metadata": metadata or {},
        "count": len(chunks),
        "dim": len(vectors[0]) if vectors else 0,
        "chunks": [
            {**c.to_dict(), "vector": v}
            for c, v in zip(chunks, vectors)
        ],
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(payload, ensure_ascii=False),
        encoding="utf-8",
    )
    tmp.replace(path)
    return path


def load_index(path):
    """Возвращает (chunks, matrix, metadata)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    chunks = data["chunks"]
    vectors = [c.pop("vector") for c in chunks]
    matrix = np.array(vectors, dtype=np.float32)
    return chunks, matrix, data["metadata"]


def search(query_vector, matrix, chunks, top_k=3):
    """Косинусный поиск. Возвращает [(score, chunk), ...]."""
    q = np.asarray(query_vector, dtype=np.float32)
    q_norm = q / (np.linalg.norm(q) + 1e-12)
    m_norms = np.linalg.norm(matrix, axis=1, keepdims=True) + 1e-12
    m_norm = matrix / m_norms
    scores = m_norm @ q_norm
    top_idx = np.argsort(-scores)[:top_k]
    return [(float(scores[i]), chunks[i]) for i in top_idx]