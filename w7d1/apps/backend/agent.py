# apps/backend/agent.py
import json
import os
from openai import OpenAI

from tools import TOOLS_SCHEMA, TOOLS_MAP
from metrics import log_llm_call
import time


client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
MODEL = "deepseek-chat"
MAX_ITERATIONS = 8

SYSTEM_PROMPT = """Ты — AI-помощник сервиса заметок. Пользователь общается с тобой на русском.

У тебя есть инструменты для работы с заметками:
- create_note(title, text, tags) — создать заметку
- search_notes(query, tag) — найти заметки по подстроке и/или тегу (точное совпадение слов)
- semantic_search_notes(query, top_k) — найти заметки по СМЫСЛУ (embeddings, RAG). Используй для запросов вида «что я писал про X», «найди заметки на тему Y»
- get_note(note_id) — получить заметку по id
- update_note(note_id, title?, text?, tags?) — обновить заметку
- delete_note(note_id) — удалить заметку
- count_notes() — количество заметок

ПРАВИЛА:
1. Если пользователь просит что-то сделать с заметками — вызывай инструменты, не отвечай «в уме».
2. Если пользователь ищет «что-то про X» или «на тему» — используй semantic_search_notes. Если ищет конкретное слово — search_notes.
3. Если данных не хватает — задай уточняющий вопрос ВМЕСТО вызова инструмента (например, «какую заметку удалить?» без id — уточни id).
4. Если инструмент вернул ошибку (ok=false) — честно сообщи пользователю, не выдумывай результат.
5. Отвечай кратко и по делу на русском.
6. Не выдумывай id, названия, содержимое — используй только то, что вернул инструмент.
7. ВАЖНО: инструменты create_note, update_note, delete_note по умолчанию
   (confirmed=false) НЕ выполняют действие, а возвращают needs_confirmation=true
   с описанием того, что будет сделано. Это НЕ ошибка — это запрос
   подтверждения. В этом случае сообщи пользователю, что действие будет
   выполнено после подтверждения (опиши, что именно: «создать заметку X»,
   «удалить заметку #3»). НЕ говори, что уже сделано. Пользователь
   подтвердит через UI — и тогда действие будет выполнено.

Примеры:
- «Создай заметку "Купить хлеб" с текстом "не забыть"» → create_note(title="Купить хлеб", text="не забыть")
- «Найди заметки про Docker» → search_notes(query="Docker")
- «Что я писал про контейнеры?» → semantic_search_notes(query="контейнеры")
- «Сколько у меня заметок?» → count_notes()
- «Удали заметку 3» → delete_note(note_id=3)
"""


def _execute_tool(name: str, args: dict) -> str:
    fn = TOOLS_MAP.get(name)
    if fn is None:
        return json.dumps({"ok": False, "error": f"unknown tool: {name}"})
    try:
        return fn(**args)
    except Exception as e:
        return json.dumps({"ok": False, "error": f"{type(e).__name__}: {e}"})


def run_agent(user_message: str) -> dict:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    tool_calls_log = []

    for iteration in range(1, MAX_ITERATIONS + 1):
        t0 = time.time()
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
                temperature=0.0,
                max_tokens=1000,
            )
            latency_ms = int((time.time() - t0) * 1000)
            u = resp.usage
            log_llm_call(
                endpoint="/agent",
                model=MODEL,
                prompt_tokens=u.prompt_tokens,
                completion_tokens=u.completion_tokens,
                latency_ms=latency_ms,
                tool_calls_count=0,  # заполним ниже
            )
        except Exception as e:
            latency_ms = int((time.time() - t0) * 1000)
            log_llm_call(endpoint="/agent", model=MODEL, prompt_tokens=0,
                         completion_tokens=0, latency_ms=latency_ms,
                         error=f"{type(e).__name__}: {str(e)[:200]}")
            raise

        choice = resp.choices[0]
        msg = choice.message

        if choice.finish_reason == "tool_calls" and msg.tool_calls:
            n_calls = len(msg.tool_calls)
            # перезаписать последнюю запись с правильным tool_calls_count
            # (проще — обновить, но чтобы не усложнять: логируем ещё раз нет,
            #  вместо этого — просто вызовем UPDATE через metrics)
            from db import get_conn
            with get_conn() as conn:
                conn.execute(
                    "UPDATE llm_calls SET tool_calls_count = ? "
                    "WHERE id = (SELECT MAX(id) FROM llm_calls WHERE endpoint='/agent')",
                    (n_calls,),
                )
                conn.commit()

            messages.append(msg.model_dump())
            for tc in msg.tool_calls:
                name = tc.function.name
                try:
                    args = json.loads(tc.function.arguments)
                except json.JSONDecodeError:
                    args = {}
                result = _execute_tool(name, args)
                tool_calls_log.append({"tool": name, "args": args,
                                       "result": result[:500]})
                messages.append({
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": result,
                })
            continue

        return {
            "answer": (msg.content or "").strip(),
            "tool_calls": tool_calls_log,
            "iterations": iteration,
        }

    return {
        "answer": "Не удалось завершить за разумное число шагов.",
        "tool_calls": tool_calls_log,
        "iterations": MAX_ITERATIONS,
    }