import os
import asyncio
from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from aiogram import Bot, Dispatcher, types
from aiogram.filters import CommandStart
from aiogram.types import WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_KEY = os.getenv("VSEGPT_API_KEY") # Ключ от VseGPT или ProxyAPI
WEBAPP_URL = os.getenv("WEBAPP_URL")   # Твой домен с https://

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
app = FastAPI()

# Подключаем единый шлюз (формат полностью совместим с OpenAI)
ai_client = AsyncOpenAI(
    api_key=API_KEY,
    base_url="https://vsegpt.ru" 
)

# Временное хранилище баланса (позже заменим на SQLite/PostgreSQL)
user_balances = {}

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚀 Открыть OmniCore AI", web_app=WebAppInfo(url=WEBAPP_URL))]
    ])
    await message.answer(
        "Добро пожаловать в **OmniCore AI**!\n\nВсе топовые нейросети (GPT-4o, Claude 3.5, Gemini) в одном окне. Нажми кнопку ниже, чтобы начать:",
        reply_markup=kb,
        parse_mode="Markdown"
    )

@app.get("/")
async def serve_frontend():
    return FileResponse("static/index.html")

@app.post("/api/chat")
async def chat_endpoint(request: Request):
    data = await request.json()
    prompt = data.get("prompt")
    model = data.get("model", "gpt-4o")
    
    # Упрощенная привязка баланса для теста (позже добавим парсинг tg.initData)
    user_id = "test_user"
    balance = user_balances.get(user_id, 500)
    cost = 5

    if balance < cost:
        return {"error": "Недостаточно энергии ⚡. Пополните баланс!"}

    try:
        response = await ai_client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=1000
        )
        reply = response.choices[0].message.content
        user_balances[user_id] = balance - cost
        return {"reply": reply, "new_balance": user_balances[user_id]}
    except Exception as e:
        return {"error": f"Ошибка API: {str(e)}"}

@app.on_event("startup")
async def on_startup():
    asyncio.create_task(dp.start_polling(bot))

