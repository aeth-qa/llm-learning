# apps/backend/llm_client.py
import os
import time
from typing import Optional

from openai import OpenAI, APITimeoutError, APIConnectionError, APIStatusError

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    timeout=30.0,
)
MODEL = "deepseek-chat"

MAX_RETRIES = 2
RETRY_DELAY_S = 1.0


def call_llm(messages, tools=None, tool_choice=None, max_tokens=1000):
    """Обёртка над chat.completions.create с retry на таймаут/сеть/5xx."""
    last_err: Optional[Exception] = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            kwargs = {
                "model": MODEL,
                "messages": messages,
                "temperature": 0.0,
                "max_tokens": max_tokens,
            }
            if tools:
                kwargs["tools"] = tools
                kwargs["tool_choice"] = tool_choice or "auto"
            return client.chat.completions.create(**kwargs)
        except (APITimeoutError, APIConnectionError) as e:
            last_err = e
        except APIStatusError as e:
            # 5xx — можно повторить; 4xx — нет (неверный ключ, 400 и т.п.)
            if e.status_code >= 500:
                last_err = e
            else:
                raise
        except Exception as e:
            last_err = e

        if attempt < MAX_RETRIES:
            time.sleep(RETRY_DELAY_S * attempt)

    raise last_err if last_err else RuntimeError("LLM call failed")