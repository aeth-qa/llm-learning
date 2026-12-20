# apps/backend/notes.py
import math
import struct
from datetime import datetime, timezone
from typing import Optional

from db import get_conn
from embeddings import embed


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _pack(vec: list[float]) -> bytes:
    return struct.pack(f"{len(vec)}f", *vec)


def _unpack(blob: bytes) -> list[float]:
    n = len(blob) // 4
    return list(struct.unpack(f"{n}f", blob))


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _row_to_dict(row, score: Optional[float] = None) -> dict:
    tags = [t for t in row["tags"].split(",") if t] if row["tags"] else []
    d = {
        "id": row["id"],
        "title": row["title"],
        "text": row["text"],
        "tags": tags,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }
    if score is not None:
        d["score"] = round(score, 4)
    return d


def _embedding_for(title: str, text: str) -> bytes:
    return _pack(embed(f"{title}\n{text}"))


def create_note(title: str, text: str, tags: Optional[list[str]] = None) -> dict:
    tags_str = ",".join(tags or [])
    now = _now()
    emb = _embedding_for(title, text)
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO notes (title, text, tags, created_at, updated_at, embedding) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (title, text, tags_str, now, now, emb),
        )
        conn.commit()
        note_id = cur.lastrowid
    return get_note(note_id)


def list_notes(tag: Optional[str] = None, q: Optional[str] = None) -> list[dict]:
    query = "SELECT * FROM notes WHERE 1=1"
    params: list = []
    if tag:
        query += " AND (',' || tags || ',') LIKE ?"
        params.append(f"%,{tag},%")
    if q:
        query += " AND (title LIKE ? OR text LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like])
    query += " ORDER BY updated_at DESC"
    with get_conn() as conn:
        rows = conn.execute(query, params).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_note(note_id: int) -> Optional[dict]:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
    return _row_to_dict(row) if row else None


def update_note(note_id: int, title: Optional[str] = None,
                text: Optional[str] = None,
                tags: Optional[list[str]] = None) -> Optional[dict]:
    current = get_note(note_id)
    if not current:
        return None
    new_title = title if title is not None else current["title"]
    new_text = text if text is not None else current["text"]
    new_tags = tags if tags is not None else current["tags"]
    emb = _embedding_for(new_title, new_text)
    now = _now()
    with get_conn() as conn:
        conn.execute(
            "UPDATE notes SET title = ?, text = ?, tags = ?, updated_at = ?, embedding = ? "
            "WHERE id = ?",
            (new_title, new_text, ",".join(new_tags), now, emb, note_id),
        )
        conn.commit()
    return get_note(note_id)


def delete_note(note_id: int) -> bool:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM notes WHERE id = ?", (note_id,))
        conn.commit()
        return cur.rowcount > 0


def count_notes() -> int:
    with get_conn() as conn:
        row = conn.execute("SELECT COUNT(*) AS c FROM notes").fetchone()
    return row["c"]


def semantic_search(query: str, top_k: int = 5) -> list[dict]:
    """Семантический поиск по заметкам (cosine similarity)."""
    q_vec = embed(query)
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM notes WHERE embedding IS NOT NULL"
        ).fetchall()
    scored = []
    for row in rows:
        score = _cosine(q_vec, _unpack(row["embedding"]))
        scored.append((score, _row_to_dict(row, score=score)))
    scored.sort(key=lambda x: -x[0])
    return [d for _, d in scored[:top_k]]


def backfill_embeddings() -> int:
    """Досчитать embeddings для заметок, у которых их нет (после миграции)."""
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM notes WHERE embedding IS NULL").fetchall()
    n = 0
    for row in rows:
        emb = _embedding_for(row["title"], row["text"])
        with get_conn() as conn:
            conn.execute("UPDATE notes SET embedding = ? WHERE id = ?",
                         (emb, row["id"]))
            conn.commit()
        n += 1
    return n
    
def get_random_note(seed: Optional[int] = None) -> Optional[dict]:
    """Вернуть случайную заметку. Если seed задан — детерминированно (одна на день)."""
    import random
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM notes").fetchall()
    if not rows:
        return None
    if seed is not None:
        rnd = random.Random(seed)
        row = rnd.choice(rows)
    else:
        row = random.choice(rows)
    return _row_to_dict(row)