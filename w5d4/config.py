# config.py
from pathlib import Path
from openai import OpenAI

# DeepSeek — для LLM-судьи (анализ разорванности)
_deepseek_key = Path(__file__).parent.parent / "key.deepseek"
deepseek_client = OpenAI(
    api_key=_deepseek_key.read_text(encoding="utf-8").strip(),
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
DEEPSEEK_MODEL = "deepseek-chat"

# OpenRouter — для embeddings (у DeepSeek нет embedding API)
_openrouter_key = Path(__file__).parent.parent / "key.openapi"
openrouter_client = OpenAI(
    api_key=_openrouter_key.read_text(encoding="utf-8").strip(),
    base_url="https://openrouter.ai/api/v1",
    timeout=60.0,
)
EMBED_MODEL = "openai/text-embedding-3-small"