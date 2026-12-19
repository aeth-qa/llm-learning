# apps/backend/main.py
import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # для MVP; потом можно сузить до домена
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(
    api_key=os.environ["DEEPSEEK_API_KEY"],
    base_url="https://api.deepseek.com",
    timeout=60.0,
)
MODEL = "deepseek-chat"


class AskRequest(BaseModel):
    question: str


class AskResponse(BaseModel):
    answer: str
    model: str


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(req: AskRequest):
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[{"role": "user", "content": req.question}],
        temperature=0.0,
        max_tokens=1000,
    )
    return AskResponse(
        answer=resp.choices[0].message.content.strip(),
        model=MODEL,
    )