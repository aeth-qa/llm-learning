# apps/backend/notes.py
from datetime import datetime, timezone
from typing import Optional

from db import get_conn


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _row_to_dict(row) -> dict:
    tags = [t for t in row["tags"].split(",") if t] if row["tags"] else []
    return {
        "id": row["id"],
        "title": row["title"],
        "text": row["text"],
        "tags": tags,
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


def create_note(title: str, text: str, tags: Optional[list[str]] = None) -> dict:
    tags_str = ",".join(tags or [])
    now = _now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO notes (title, text, tags, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (title, text, tags_str, now, now),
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
    now = _now()
    with get_conn() as conn:
        conn.execute(
            "UPDATE notes SET title = ?, text = ?, tags = ?, updated_at = ? "
            "WHERE id = ?",
            (new_title, new_text, ",".join(new_tags), now, note_id),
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