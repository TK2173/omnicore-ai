import os
import asyncio
import aiosqlite
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from openai import AsyncOpenAI
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
VSEGPT_KEY = os.getenv("VSEGPT_API_KEY")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

ai_client = AsyncOpenAI(
    api_key=VSEGPT_KEY,
    base_url="https://vsegpt.ru"
)

# Список моделей: ключ -> (Название для кнопки, ID модели в VseGPT, Цена в ⚡)
MODELS = {
    "gpt4o": ("🟢 GPT-4o", "openai/gpt-4o", 5),
    "claude": ("🟠 Claude 3.5 Sonnet", "anthropic/claude-3.5-sonnet", 6),
    "gemini": ("🔵 Gemini 1.5 Pro", "google/gemini-pro-1.5", 4),
    "o1": ("🟣 OpenAI o1-mini", "openai/o1-mini", 8),
}

DB_PATH = "users.db"

async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                balance INTEGER DEFAULT 50,
                model TEXT DEFAULT 'gpt4o'
            )
        """)
        await db.commit()

async def get_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT balance, model FROM users WHERE user_id = ?", (user_id,)) as cursor:
            row = await cursor.fetchone()
            if not row:
                await db.execute("INSERT INTO users (user_id, balance, model) VALUES (?, 50, 'gpt4o')", (user_id,))
                await db.commit()
                return 50, "gpt4o"
            return row[0], row[1]

def main_menu_kb(current_model: str):
    buttons = []
    for key, (name, _, cost) in MODELS.items():
        mark = "✅ " if key == current_model else ""
        buttons.append([InlineKeyboardButton(text=f"{mark}{name} ({cost} ⚡)", callback_data=f"set_model:{key}")])
    buttons.append([
        InlineKeyboardButton(text="💰 Баланс", callback_data="balance"),
        InlineKeyboardButton(text="➕ Пополнить", callback_data="topup")
    ])
    return InlineKeyboardMarkup(inline_keyboard=buttons)

@dp.message(CommandStart())
async def cmd_start(message: types.Message):
    balance, model = await get_user(message.from_user.id)
    model_name = MODELS[model][0]
    await message.answer(
        f"⚡ **OmniCore AI** — все нейросети в одном месте.\n\n"
        f"• Текущая модель: **{model_name}**\n"
        f"• Твой баланс: **{balance} ⚡**\n\n"
        f"Просто напиши свой вопрос в чат или выбери другую нейросеть ниже:",
        reply_markup=main_menu_kb(model),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data.startswith("set_model:"))
async def change_model(callback: types.CallbackQuery):
    new_model = callback.data.split(":")[1]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("UPDATE users SET model = ? WHERE user_id = ?", (new_model, callback.from_user.id))
        await db.commit()
    
    balance, _ = await get_user(callback.from_user.id)
    await callback.message.edit_text(
        f"✅ Модель изменена на **{MODELS[new_model][0]}**\n"
        f"• Твой баланс: **{balance} ⚡**\n\n"
        f"Напиши свой запрос в чат:",
        reply_markup=main_menu_kb(new_model),
        parse_mode="Markdown"
    )

@dp.callback_query(F.data == "balance")
async def show_balance(callback: types.CallbackQuery):
    balance, model = await get_user(callback.from_user.id)
    await callback.answer(f"У тебя осталось {balance} ⚡", show_alert=True)

@dp.callback_query(F.data == "topup")
async def topup_info(callback: types.CallbackQuery):
    await callback.message.answer(
        "💳 **Пополнение баланса:**\n\n"
        "• 500 ⚡ — 149 ₽\n"
        "• 1 500 ⚡ — 390 ₽\n"
        "• 5 000 ⚡ — 990 ₽\n\n"
        "*(Здесь мы подключим кнопку оплаты ЮKassa / СБП)*",
        parse_mode="Markdown"
    )
    await callback.answer()

@dp.message(F.text)
async def handle_prompt(message: types.Message):
    balance, model_key = await get_user(message.from_user.id)
    name, api_model, cost = MODELS[model_key]

    if balance < cost:
        await message.answer(
            f"❌ Недостаточно энергии (нужно {cost} ⚡, а у тебя {balance} ⚡).\nНажми /start, чтобы пополнить баланс."
        )
        return

    wait_msg = await message.answer(f"⏳ *{name} генерирует ответ...*", parse_mode="Markdown")

    try:
        response = await ai_client.chat.completions.create(
            model=api_model,
            messages=[{"role": "user", "content": message.text}],
            max_tokens=1500
        )
        reply = response.choices[0].message.content
        new_balance = balance - cost

        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute("UPDATE users SET balance = ? WHERE user_id = ?", (new_balance, message.from_user.id))
            await db.commit()

        await wait_msg.edit_text(f"{reply}\n\n—\n_{name} • Остаток: {new_balance} ⚡_", parse_mode="Markdown")
    except Exception as e:
        await wait_msg.edit_text(f"⚠️ Ошибка при обращении к нейросети: {e}")

async def main():
    await init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
