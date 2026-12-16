# embeddings_local.py
import json
import urllib.request
import urllib.error

OLLAMA_URL = "http://localhost:11434"
EMBED_MODEL = "nomic-embed-text"


def embed_one(text):
    """Возвращает вектор эмбеддинга через Ollama."""
    for endpoint, payload in [
        ("/api/embed", {"model": EMBED_MODEL, "input": text}),
        ("/api/embeddings", {"model": EMBED_MODEL, "prompt": text}),
    ]:
        try:
            req = urllib.request.Request(
                f"{OLLAMA_URL}{endpoint}",
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if "embeddings" in data:
                return data["embeddings"][0]
            if "embedding" in data:
                return data["embedding"]
        except urllib.error.HTTPError:
            continue
    raise RuntimeError("Не удалось получить embedding через Ollama")


def embed_batch(texts):
    return [embed_one(t) for t in texts]