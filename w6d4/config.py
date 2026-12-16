# w6d4/config.py
from pathlib import Path
from openai import OpenAI

key_file = Path(__file__).parent.parent / "key.deepseek"
client = OpenAI(
    api_key=key_file.read_text(encoding="utf-8").strip(),
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
MODEL = "deepseek-chat"