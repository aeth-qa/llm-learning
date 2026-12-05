# task_memory.py
import json
import re
from config import deepseek_client, DEEPSEEK_MODEL

FENCE = "`" * 3

EXTRACT_PROMPT = """Обнови память задачи на основе нового сообщения пользователя.

ТЕКУЩАЯ ПАМЯТЬ:
Цель: {goal}
Текущая тема: {topic}
Ограничения: {constraints}

НОВОЕ СООБЩЕНИЕ:
{message}

Верни ТОЛЬКО JSON без markdown:
{{
  "goal": "главная цель диалога. Если цель уже установлена и новое сообщение ей не противоречит — оставь её как есть.",
  "current_topic": "текущая тема обсуждения (обновляется каждый ход)",
  "new_constraints": ["список НОВЫХ ограничений/требований из сообщения, если есть"],
  "new_clarifications": ["список НОВЫХ уточнений/деталей, если есть"]
}}
"""


class TaskMemory:
    def __init__(self):
        self.turns = []              # [{role, content, reconstructed?}]
        self.goal = ""
        self.current_topic = ""
        self.constraints = []
        self.clarifications = []
        self.stats = {"extractor_calls": 0, "extractor_tokens": 0}

    def add_user(self, text, reconstructed):
        self.turns.append({"role": "user", "content": text,
                           "reconstructed": reconstructed})

    def add_assistant(self, text, sources):
        self.turns.append({"role": "assistant", "content": text,
                           "sources": sources})

    def update(self, user_msg):
        """LLM-экстрактор обновляет goal/topic/constraints."""
        prompt = EXTRACT_PROMPT.format(
            goal=self.goal or "(не установлена)",
            topic=self.current_topic or "(не установлена)",
            constraints="; ".join(self.constraints) or "(нет)",
            message=user_msg,
        )
        try:
            resp = deepseek_client.chat.completions.create(
                model=DEEPSEEK_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.0, max_tokens=300,
            )
            self.stats["extractor_calls"] += 1
            self.stats["extractor_tokens"] += resp.usage.total_tokens
            raw = resp.choices[0].message.content.strip()
            if raw.startswith(FENCE):
                raw = re.sub(r"^```(?:json)?\s*", "", raw)
                raw = re.sub(r"\s*```$", "", raw)
            data = json.loads(raw)
            if data.get("goal"):
                self.goal = data["goal"]
            if data.get("current_topic"):
                self.current_topic = data["current_topic"]
            for c in data.get("new_constraints", []) or []:
                if c and c not in self.constraints:
                    self.constraints.append(c)
            for c in data.get("new_clarifications", []) or []:
                if c and c not in self.clarifications:
                    self.clarifications.append(c)
        except Exception:
            pass

    def history_text(self, max_turns=8):
        """Последние max_turns реплик для контекста."""
        recent = self.turns[-max_turns:]
        lines = []
        for t in recent:
            if t["role"] == "user":
                lines.append(f"USER: {t['content']}")
            else:
                lines.append(f"ASSISTANT: {t['content'][:200]}")
        return "\n".join(lines) if lines else "(пусто)"

    def summary_text(self):
        parts = []
        if self.goal:
            parts.append(f"Цель: {self.goal}")
        if self.current_topic:
            parts.append(f"Текущая тема: {self.current_topic}")
        if self.constraints:
            parts.append(f"Ограничения: {', '.join(self.constraints)}")
        if self.clarifications:
            parts.append(f"Уточнено: {', '.join(self.clarifications[:3])}")
        return "\n".join(parts) if parts else "(память пуста)"