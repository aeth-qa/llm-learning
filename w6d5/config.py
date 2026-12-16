# config.py
from pathlib import Path
from openai import OpenAI

key_file = Path(__file__).parent.parent / "key.deepseek"
cloud_client = OpenAI(
    api_key=key_file.read_text(encoding="utf-8").strip(),
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
CLOUD_MODEL = "deepseek-chat"

OLLAMA_URL = "http://localhost:11434"
LOCAL_MODEL = "qwen3.5:4b"

# DeepSeek pricing (USD per 1M tokens)
PRICE_IN = 0.27
PRICE_OUT = 1.10