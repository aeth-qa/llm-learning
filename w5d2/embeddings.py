# embeddings.py
from config import openrouter_client, EMBED_MODEL

BATCH_SIZE = 32   # OpenRouter принимает до ~64 входов за раз


def embed_batch(texts):
    """Возвращает список векторов (list[list[float]])."""
    if not texts:
        return []
    all_vectors = []
    for i in range(0, len(texts), BATCH_SIZE):
        batch = texts[i:i + BATCH_SIZE]
        resp = openrouter_client.embeddings.create(
            model=EMBED_MODEL, input=batch,
        )
        all_vectors.extend([d.embedding for d in resp.data])
    return all_vectors


def embed_one(text):
    return embed_batch([text])[0]