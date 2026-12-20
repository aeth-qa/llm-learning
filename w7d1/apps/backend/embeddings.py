# apps/backend/embeddings.py
import os
import httpx

OPENROUTER_URL = "https://openrouter.ai/api/v1/embeddings"
EMBED_MODEL = "openai/text-embedding-3-small"
_KEY = os.environ["OPENROUTER_API_KEY"]


def embed(text: str) -> list[float]:
    """Получить embedding через OpenRouter."""
    headers = {
        "Authorization": f"Bearer {_KEY}",
        "Content-Type": "application/json",
    }
    body = {"model": EMBED_MODEL, "input": text}
    with httpx.Client(timeout=30.0) as client:
        r = client.post(OPENROUTER_URL, json=body, headers=headers)
        r.raise_for_status()
        data = r.json()
    return data["data"][0]["embedding"]