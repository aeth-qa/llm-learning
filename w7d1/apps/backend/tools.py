# apps/backend/tools.py
import json
from typing import Optional

from notes import (create_note as db_create, list_notes as db_list,
                   get_note as db_get, update_note as db_update,
                   delete_note as db_delete, count_notes as db_count,
                   semantic_search as db_semantic)


def tool_create_note(title: str, text: str, tags: Optional[list[str]] = None) -> str:
    """Создать новую заметку. Возвращает JSON с id и полями."""
    try:
        note = db_create(title, text, tags or [])
        return json.dumps({"ok": True, "note": note}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)


def tool_search_notes(query: str = "", tag: str = "") -> str:
    """Найти заметки по подстроке в title/text (query) и/или по тегу (tag)."""
    try:
        notes = db_list(tag=tag or None, q=query or None)
        return json.dumps({"ok": True, "count": len(notes), "notes": notes},
                          ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)


def tool_get_note(note_id: int) -> str:
    """Получить одну заметку по id."""
    note = db_get(note_id)
    if not note:
        return json.dumps({"ok": False, "error": f"note {note_id} not found"},
                          ensure_ascii=False)
    return json.dumps({"ok": True, "note": note}, ensure_ascii=False)


def tool_update_note(note_id: int, title: Optional[str] = None,
                     text: Optional[str] = None,
                     tags: Optional[list[str]] = None) -> str:
    """Обновить заметку: можно передать любое подмножество title/text/tags."""
    note = db_update(note_id, title, text, tags)
    if not note:
        return json.dumps({"ok": False, "error": f"note {note_id} not found"},
                          ensure_ascii=False)
    return json.dumps({"ok": True, "note": note}, ensure_ascii=False)


def tool_delete_note(note_id: int) -> str:
    """Удалить заметку по id."""
    ok = db_delete(note_id)
    if not ok:
        return json.dumps({"ok": False, "error": f"note {note_id} not found"},
                          ensure_ascii=False)
    return json.dumps({"ok": True, "deleted_id": note_id}, ensure_ascii=False)


def tool_count_notes() -> str:
    """Вернуть количество заметок."""
    try:
        return json.dumps({"ok": True, "count": db_count()}, ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

def tool_semantic_search_notes(query: str, top_k: int = 5) -> str:
    """Найти заметки по смыслу запроса (семантический поиск через embeddings)."""
    try:
        notes = db_semantic(query, top_k=top_k)
        return json.dumps({"ok": True, "count": len(notes), "notes": notes},
                          ensure_ascii=False)
    except Exception as e:
        return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False)

# ─── Схемы для LLM (OpenAI tool calling) ────────────────────
TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "create_note",
            "description": "Создать новую заметку с заголовком, текстом и (опционально) тегами.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string", "description": "Заголовок заметки"},
                    "text": {"type": "string", "description": "Текст заметки"},
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Список тегов (опционально)",
                    },
                },
                "required": ["title", "text"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_notes",
            "description": "Найти заметки по подстроке в заголовке/тексте (query) или по тегу (tag). Оба аргумента опциональны; можно комбинировать.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Подстрока для поиска в title/text"},
                    "tag": {"type": "string", "description": "Тег для фильтра"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_note",
            "description": "Получить одну заметку по её id.",
            "parameters": {
                "type": "object",
                "properties": {"note_id": {"type": "integer"}},
                "required": ["note_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_note",
            "description": "Обновить заметку по id. Можно передать любое подмножество title/text/tags.",
            "parameters": {
                "type": "object",
                "properties": {
                    "note_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "text": {"type": "string"},
                    "tags": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["note_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "delete_note",
            "description": "Удалить заметку по id.",
            "parameters": {
                "type": "object",
                "properties": {"note_id": {"type": "integer"}},
                "required": ["note_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_notes",
            "description": "Вернуть общее количество заметок.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "semantic_search_notes",
            "description": "Найти заметки по СМЫСЛУ запроса (семантический поиск, embeddings). Используй, когда пользователь ищет «что-то про X», а не точное слово. Возвращает заметки с оценкой релевантности (score).",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Запрос на естественном языке"},
                    "top_k": {"type": "integer", "description": "Сколько заметок вернуть (по умолчанию 5)"},
                },
                "required": ["query"],
            },
        },
    },
]

TOOLS_MAP = {
    "create_note": tool_create_note,
    "search_notes": tool_search_notes,
    "get_note": tool_get_note,
    "update_note": tool_update_note,
    "delete_note": tool_delete_note,
    "count_notes": tool_count_notes,
    "semantic_search_notes": tool_semantic_search_notes,
}