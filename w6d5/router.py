# router.py
"""Routing rules — IN CODE, not in a prompt.

Three routes:
  local_only  — private data, never leave device
  cloud_only  — complex queries, go straight to cloud
  try_local   — simple queries, local first, escalate if validation fails
"""

PRIVATE_KEYWORDS = [
    # auth
    "парол", "password", "секрет", "secret", "ключ",
    # identity
    "паспорт", "снилс", "инн", "лично", "конфиденц",
    # finance
    "зарплат", "зарабат", "salary", "income", "доход",
    "карт", "card", "счет", "account", "банк",
    # contact
    "телефон", "phone", "адрес", "address", "email", "почт",
    # health
    "медиц", "medical", "диагноз", "diagnosis", "болезн",
    "лекарств", "врач", "симптом", "лечен", "лечить", "мигрен",
    "терап", "таблетк",
]

COMPLEX_KEYWORDS = [
    "напиши код", "write code", "реализуй", "implement",
    "алгоритм", "algorithm", "докажи", "prove",
    "сравни", "compare", "проанализируй", "analyze",
    "стих", "poem", "рассказ", "story", "эссе", "essay",
    "объясни подробно", "explain in detail",
    "реши задачу", "solve", "вычисли", "calculate",
]


def _contains_any(text, patterns):
    low = text.lower()
    return [p for p in patterns if p in low]


def classify(question: str) -> dict:
    """Pure code — deterministic, testable, no LLM involved."""
    private = _contains_any(question, PRIVATE_KEYWORDS)
    complex_ = _contains_any(question, COMPLEX_KEYWORDS)
    words = len(question.split())

    if private:
        return {"route": "local_only",
                "reason": f"private_data: {', '.join(private[:2])}"}

    if complex_ or words > 50:
        return {"route": "cloud_only",
                "reason": f"complex: {', '.join(complex_[:2]) or f'{words} words'}"}

    return {"route": "try_local", "reason": "simple_question"}


def should_escalate(local_result: dict) -> tuple:
    """Check if local answer is bad enough to escalate to cloud."""
    if "error" in local_result:
        return True, f"error: {local_result['error'][:60]}"

    answer = local_result.get("answer", "").strip()
    if not answer:
        return True, "empty_answer"
    if len(answer) < 15:
        return True, f"too_short ({len(answer)} chars)"

    low = answer.lower()
    refusal_markers = [
        "не знаю", "не могу ответить", "затрудняюсь",
        "не уверен", "сложно сказать", "не имею информации",
        "не могу помочь", "не в состоянии",
    ]
    for p in refusal_markers:
        if p in low:
            return True, f"refusal: {p}"

    return False, "ok"