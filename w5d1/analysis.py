# analysis.py
import json
import re

from config import deepseek_client, DEEPSEEK_MODEL

FENCE = "`" * 3


# ─── Эвристики ────────────────────────────────────────────────────────────
def heuristic_analysis(chunk_text, prev_text="", next_text=""):
    """Быстрые правила. Возвращает dict с 5 метриками + reason."""
    text = chunk_text.strip()
    first_line = text.split("\n", 1)[0] if text else ""
    last_line = text.rsplit("\n", 1)[-1] if text else ""
    result = {
        "breaks_sentence": False,
        "breaks_function": False,
        "breaks_table": False,
        "breaks_list": False,
        "missing_context": False,
        "reason": "",
    }
    reasons = []

    # 1. Предложение
    last_chars = text[-15:].rstrip()
    if last_chars and last_chars[-1] not in ".!?:;)\"'»" and not text.endswith(FENCE):
        # закончилось на середине, если последнее слово — союз/предлог
        bad_endings = re.search(r"\b(и|но|а|или|что|как|если|когда|потому|также)\s*$",
                                last_chars.lower())
        if bad_endings or last_chars.endswith((",", "—", "-")):
            result["breaks_sentence"] = True
            reasons.append("ends mid-sentence")

    # 2. Функция (код)
    has_def = bool(re.search(r"\bdef\s+\w+\s*\(", text))
    has_body = any(line.startswith(("    ", "\t")) or line.strip().startswith("return")
                   for line in text.split("\n"))
    if has_body and not has_def and (FENCE not in text or text.count(FENCE) < 2):
        result["breaks_function"] = True
        reasons.append("code without def signature")

    # 3. Таблица
    has_pipes = "|" in text
    if has_pipes:
        lines = [l for l in text.split("\n") if l.strip()]
        pipe_lines = [l for l in lines if l.strip().startswith("|")]
        # если есть строки с |, но это не полноценная таблица
        # (нет разделителя |---| или не начинается/не заканчивается на |)
        if pipe_lines and not any("---" in l for l in pipe_lines):
            result["breaks_table"] = True
            reasons.append("table without separator row")

    # 4. Список
    if re.search(r"(^|\n)\s*(-|\d+\.)\s*$", text):
        result["breaks_list"] = True
        reasons.append("list item without continuation")

    # 5. Контекст
    starts_with_heading = first_line.strip().startswith("#")
    prev_had_heading = bool(re.search(r"^#{1,3}\s", prev_text.strip())) if prev_text else False
    if prev_had_heading and not starts_with_heading:
        result["missing_context"] = True
        reasons.append("follows heading but has no own heading")

    result["reason"] = "; ".join(reasons)
    return result


# ─── LLM-судья ────────────────────────────────────────────────────────────
JUDGE_PROMPT = """Ты — анализатор качества нарезки документа на чанки.
Определи, есть ли в чанке проблемы, связанные с разрывом контекста.

ДОКУМЕНТ: {source}
ЧАНК #{chunk_id}
СЕКЦИЯ: {section}

---
{chunk_text}
---

ХВОСТ ПРЕДЫДУЩЕГО ЧАНКА (для контекста):
---
{prev_tail}
---

НАЧАЛО СЛЕДУЮЩЕГО ЧАНКА (для контекста):
---
{next_head}
---

Оцени каждую проблему как true/false:

1. breaks_sentence — чанк начинается или заканчивается на середине предложения
   (например, обрывается на запятой, союзе, без завершающей точки).

2. breaks_function — если это код, разорвана ли функция посередине
   (есть тело функции без def, или def без закрывающей части).

3. breaks_table — если это таблица, разорвана ли она
   (нет шапки, нет разделителя, или часть строк в одном чанке, часть в другом).

4. breaks_list — разорван ли нумерованный или маркированный список
   (пункт начат в одном чанке, продолжается в другом).

5. missing_context — непонятно, о чём речь, потому что заголовок/секция
   остались в другом чанке.

Будь толерантен к естественным паузам текста (конец абзаца, конец секции).
Считай проблемой только реальные разрывы смысла.

Верни ТОЛЬКО валидный JSON без markdown:
{{"breaks_sentence": true|false, "breaks_function": true|false, "breaks_table": true|false, "breaks_list": true|false, "missing_context": true|false, "reason": "кратко"}}
"""


def llm_analysis(chunk, prev_chunk=None, next_chunk=None):
    """Один вызов DeepSeek на чанк. Возвращает dict с 5 метриками."""
    prev_tail = (prev_chunk["text"][-200:] if prev_chunk else "") or "(нет)"
    next_head = (next_chunk["text"][:200] if next_chunk else "") or "(нет)"
    prompt = JUDGE_PROMPT.format(
        source=chunk.get("source", "?"),
        chunk_id=chunk.get("chunk_id", "?"),
        section=chunk.get("section", "") or "(без секции)",
        chunk_text=chunk["text"][:1500],
        prev_tail=prev_tail,
        next_head=next_head,
    )
    try:
        resp = deepseek_client.chat.completions.create(
            model=DEEPSEEK_MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.0,
            max_tokens=300,
        )
        raw = resp.choices[0].message.content.strip()
        if raw.startswith(FENCE):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        data = json.loads(raw)
        return {
            "breaks_sentence": bool(data.get("breaks_sentence")),
            "breaks_function": bool(data.get("breaks_function")),
            "breaks_table": bool(data.get("breaks_table")),
            "breaks_list": bool(data.get("breaks_list")),
            "missing_context": bool(data.get("missing_context")),
            "reason": str(data.get("reason", ""))[:200],
        }
    except Exception as e:
        return {
            "breaks_sentence": False,
            "breaks_function": False,
            "breaks_table": False,
            "breaks_list": False,
            "missing_context": False,
            "reason": f"ERROR: {type(e).__name__}: {str(e)[:100]}",
        }


METRICS = ["breaks_sentence", "breaks_function",
           "breaks_table", "breaks_list", "missing_context"]


def aggregate(results):
    """Считает, сколько чанков имеют каждую проблему."""
    total = len(results)
    counts = {m: sum(1 for r in results if r[m]) for m in METRICS}
    return {"total": total, "counts": counts}