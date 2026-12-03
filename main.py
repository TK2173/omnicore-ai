import os
import time
import json
import urllib.parse
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse
from openai import AsyncOpenAI

app = FastAPI()

ai_client = AsyncOpenAI(
    api_key=os.environ.get("VSEGPT_API_KEY"),
    base_url="https://vsegpt.ru"
)

MODELS = {
    "GPT-4o": ("openai/gpt-4o-mini", 5),
    "Claude 3.5 Sonnet": ("anthropic/claude-3-haiku", 6),
    "OpenAI o1-mini": ("openai/o1-mini", 10),
    "Gemini 1.5 Pro": ("google/gemini-flash-1.5", 4)
}

DAILY_LIMIT = 50
users_db = {}

def get_user_id(init_data: str) -> str:
    try:
        parsed = dict(urllib.parse.parse_qsl(init_data))
        user_json = json.loads(parsed.get("user", "{}"))
        return str(user_json.get("id", "guest"))
    except Exception:
        return "guest"

def check_balance(uid: str) -> int:
    now = time.time()
    user = users_db.get(uid)
    if not user or (now - user["reset_at"]) >= 86400:
        users_db[uid] = {"tokens": DAILY_LIMIT, "reset_at": now}
    return users_db[uid]["tokens"]

@app.get("/")
async def index():
    return FileResponse("index.html")

@app.post("/api/chat")
async def chat(request: Request):
    data = await request.json()
    prompt = data.get("prompt", "").strip()
    model_name = data.get("model", "GPT-4o")
    uid = get_user_id(data.get("initData", ""))

    api_model, cost = MODELS.get(model_name, ("openai/gpt-4o-mini", 5))
    balance = check_balance(uid)

    if balance < cost:
        return {"error": f"Дневной лимит исчерпан (нужно {cost} ток., осталось {balance}). Возвращайся завтра!"}

    try:
        res = await ai_client.chat.completions.create(
            model=api_model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=800
        )
        reply = res.choices[0].message.content
        users_db[uid]["tokens"] -= cost
        return {"reply": reply, "balance": users_db[uid]["tokens"]}
    except Exception as e:
        return {"error": f"Ошибка API: {str(e)}"}
