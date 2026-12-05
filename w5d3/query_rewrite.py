# query_rewrite.py
import re

from config import deepseek_client, DEEPSEEK_MODEL

REWRITE_PROMPT = """Перепиши вопрос пользователя в короткий поисковый запрос (3–5 ключевых слов).
Сохрани точные термины (имена функций, номер версии, код ошибки).
Верни ТОЛЬКО переформулированный запрос, без пояснений и кавычек.

Вопрос: {question}
"""


def rewrite(question):
    try:
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": REWRITE_PROMPT.format(question=question)}],
            temperature=0.0,
            max_tokens=50,
        )
        raw = resp.choices[0].message.content.strip()
        raw = raw.strip("\"'`").strip()
        return raw or question
    except Exception:
        return question