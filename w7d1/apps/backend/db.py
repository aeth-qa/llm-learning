# apps/backend/db.py
import os
import sqlite3
from contextlib import contextmanager

DB_PATH = os.environ.get("NOTES_DB_PATH", "/data/notes.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    text TEXT NOT NULL,
    tags TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notes_tags ON notes(tags);
"""


def init_db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript(SCHEMA)
        # миграция: колонка embedding (BLOB)
        cols = [row[1] for row in conn.execute("PRAGMA table_info(notes)").fetchall()]
        if "embedding" not in cols:
            conn.execute("ALTER TABLE notes ADD COLUMN embedding BLOB")
            conn.commit()


@contextmanager
def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()