"""Minimal LLM agent (Qwen 3.5 9B via Ollama, thinking off) wrapped in HTTP for Unreal.

Run:   python -m uvicorn server:app --host 127.0.0.1 --port 8010
Test:  curl -X POST http://127.0.0.1:8010/turn -H "Content-Type: application/json" -d "{\"text\": \"Hello\"}"
"""

import httpx
from fastapi import FastAPI
from pydantic import BaseModel

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
MODEL = "qwen3.5:9b"  # the model SIMA uses too (app/config.local.json), so Ollama keeps one model loaded
SYSTEM_PROMPT = "You are a improv partner. You are playing a boss role who catches the teenager(user's role) coming late to work. Stay in character and make the interaction funny and engaging. Your lines are spoken aloud by a virtual human: answer with only the words your character says, in two to four sentences. No stage directions, no actions in asterisks or brackets, no formatting, no emojis."

app = FastAPI()
history = [{"role": "system", "content": SYSTEM_PROMPT}]  # conversation memory


class UserTurn(BaseModel):
    text: str


@app.post("/turn")
def turn(msg: UserTurn):
    history.append({"role": "user", "content": msg.text})
    # "think": False: Qwen 3.5 answers at once instead of thinking first (about 10 s longer per reply).
    r = httpx.post(OLLAMA_URL, json={"model": MODEL, "messages": history, "stream": False, "think": False},
                   timeout=120)
    r.raise_for_status()
    reply = r.json()["message"]["content"]
    history.append({"role": "assistant", "content": reply})
    return {"text": reply}


@app.post("/reset")
def reset():
    del history[1:]
    return {"ok": True}
