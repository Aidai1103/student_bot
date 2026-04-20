import asyncio
import logging
import httpx
import asyncpg  
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

# --- НАСТРОЙКИ ---
TOKEN = "8279587583:AAGpCG42nH61k2Qi7OQQmVdEqcvQyxeNWwM"
NEON_DATABASE_URL = "postgresql://neondb_owner:npg_Td7sXBvKJrp4@ep-aged-hill-anri363j-pooler.c-6.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"

GEMINI_API_KEY = "AIzaSyBHyOX-M3oeDKagqPpvGVgAEy5Q4fPm-OI"
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=TOKEN)
dp = Dispatcher()


db_pool = None

# --- СОСТОЯНИЯ И КЛАССЫ ---
class AuthStates(StatesGroup):
    wait_for_id = State()
    wait_for_ai_question = State()

class FAQClick(CallbackData, prefix="faq"):
    id: int

class DayClick(CallbackData, prefix="day"):
    name: str

# --- ЛОГИКА ИИ (GEMINI) ---
async def ask_university_ai(question):
    system_prompt = (
        "Ты — помощник университета. Отвечай кратко (до 3 предложений). "
        "Знаешь про: 1. Допуск к защите (заявление, антиплагиат >70%), 2. Оформление (TNR, 14, 1.5)."
    )
    payload = {"contents": [{"parts": [{"text": f"{system_prompt}\n\nВопрос: {question}"}]}]}
    async with httpx.AsyncClient() as client:
        try:
            for attempt in range(3):
                response = await client.post(GEMINI_URL, json=payload, timeout=20.0)
                if response.status_code == 200:
                    result = response.json()
                    return result['candidates'][0]['content']['parts'][0]['text']
                elif response.status_code == 429:
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                else:
                    return f"🤖 Ошибка ИИ ({response.status_code})."
            return "🤖 Сервер ИИ занят."
        except Exception as e:
            return "⚠️ Ошибка связи с ИИ."

# --- РАБОТА С NEON (POSTGRESQL) ---
async def init_db():
    global db_pool
    # Создаем пул соединений (рекомендуется для ботов)
    db_pool = await asyncpg.create_pool(NEON_DATABASE_URL)
    
    async with db_pool.acquire() as conn:
        # Авторизация студентов
        await conn.execute('CREATE TABLE IF NOT EXISTS students_auth (student_id TEXT PRIMARY KEY, name TEXT)')
        await conn.execute('TRUNCATE students_auth')
        await conn.executemany(
            'INSERT INTO students_auth (student_id, name) VALUES ($1, $2)',
            [("1001", "Айдай Нуралиева"), ("2002", "Алия Асыранкулова"), ("3003", "Нуржан Токтогулова")]
        )
        
        # FAQ
        await conn.execute('CREATE TABLE IF NOT EXISTS faq (id SERIAL PRIMARY KEY, question TEXT, answer TEXT)')
        await conn.execute('TRUNCATE faq RESTART IDENTITY')
        await conn.executemany(
            'INSERT INTO faq (question, answer) VALUES ($1, $2)',
            [
                ("📄 Где заказать справку?", "Заявку можно подать в Личном кабинете или в МФЦ (каб. 101)."),
                ("🪪 Утерян студенческий", "Обратитесь в бюро пропусков. Штраф 300 руб."),
                ("📅 Сроки сессии", "Зачеты с 22 декабря. Экзамены с 9 января.")
          
            ]
        )
        
        # Расписание
        await conn.execute('DROP TABLE IF EXISTS schedule')
        await conn.execute('CREATE TABLE schedule (id SERIAL PRIMARY KEY, day TEXT, lesson TEXT, time TEXT)')
        await conn.executemany(
            'INSERT INTO schedule (day, lesson, time) VALUES ($1, $2, $3)',
            [("Понедельник", "Программирование", "10:00"), ("Вторник", "Физика", "08:30")]
        )

# --- КЛАВИАТУРЫ ---
def get_main_menu():
    builder = ReplyKeyboardBuilder()
    builder.row(types.KeyboardButton(text="📅 Расписание"), types.KeyboardButton(text="🤖 AI-помощник"))
    builder.row(types.KeyboardButton(text="💬 FAQ"), types.KeyboardButton(text="👤 Профиль"))
    builder.row(types.KeyboardButton(text="🔔 Напоминания"), types.KeyboardButton(text="🚪 Выйти"))
    return builder.as_markup(resize_keyboard=True)

def get_days_keyboard():
    days = ["Понедельник", "Вторник", "Среда", "Четверг", "Пятница"]
    builder = InlineKeyboardBuilder()
    for day in days:
        builder.button(text=day, callback_data=DayClick(name=day))
    builder.adjust(2)
    return builder.as_markup()

# --- ОБРАБОТЧИКИ ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🔐 **Вход в систему**\n\nВведите ваш ID (1001, 2002, 3003):")
    await state.set_state(AuthStates.wait_for_id)

@dp.message(AuthStates.wait_for_id)
async def process_auth(message: types.Message, state: FSMContext):
    student_id = message.text.strip()
    async with db_pool.acquire() as conn:
        # В Postgres используем $1 вместо ?
        name = await conn.fetchval('SELECT name FROM students_auth WHERE student_id = $1', student_id)
    
    if name:
        await state.update_data(name=name, id=student_id)
        await message.answer(f"✅ Добро пожаловать, **{name}**!", reply_markup=get_main_menu(), parse_mode="Markdown")
        await state.set_state(None)
    else:
        await message.answer("❌ ID не найден.")

@dp.message(F.text == "🤖 AI-помощник")
async def ai_mode_start(message: types.Message, state: FSMContext):
    await message.answer("🤖 **AI-режим включен.**\nЗадавайте вопросы по документам.")
    await state.set_state(AuthStates.wait_for_ai_question)

@dp.message(AuthStates.wait_for_ai_question)
async def ai_handle_question(message: types.Message, state: FSMContext):
    if message.text in ["📅 Расписание", "💬 FAQ", "👤 Профиль", "🚪 Выйти", "🔔 Напоминания"]:
        await state.set_state(None)
        if message.text == "📅 Расписание": await show_days(message)
        return

    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    answer = await ask_university_ai(message.text)
    await message.answer(f"🤖 {answer}")

@dp.message(F.text == "📅 Расписание")
async def show_days(message: types.Message):
    await message.answer("📅 Выберите день:", reply_markup=get_days_keyboard())

@dp.callback_query(DayClick.filter())
async def show_schedule_for_day(callback: types.CallbackQuery, callback_data: DayClick):
    async with db_pool.acquire() as conn:
        rows = await conn.fetch('SELECT lesson, time FROM schedule WHERE day = $1', callback_data.name)
    
    text = f"📅 **{callback_data.name}:**\n" + ("\n".join([f"🔹 {r['lesson']} — {r['time']}" for r in rows]) if rows else "Занятий нет.")
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()

@dp.message(F.text == "💬 FAQ")
async def faq_menu(message: types.Message):
    async with db_pool.acquire() as conn:
        rows = await conn.fetch('SELECT id, question FROM faq')
    
    builder = InlineKeyboardBuilder()
    for row in rows:
        builder.row(types.InlineKeyboardButton(text=row['question'], callback_data=FAQClick(id=row['id']).pack()))
    await message.answer("❓ **FAQ из облака:**", reply_markup=builder.as_markup(), parse_mode="Markdown")

@dp.callback_query(FAQClick.filter())
async def faq_answer(callback: types.CallbackQuery, callback_data: FAQClick):
    async with db_pool.acquire() as conn:
        answer = await conn.fetchval('SELECT answer FROM faq WHERE id = $1', callback_data.id)
    if answer: 
        await callback.message.answer(f"✅ {answer}")
    await callback.answer()

@dp.message(F.text == "👤 Профиль")
async def profile(message: types.Message, state: FSMContext):
    data = await state.get_data()
    await message.answer(f"👤 **Профиль:** {data.get('name', 'Гость')}\nID: `{data.get('id', 'N/A')}`", parse_mode="Markdown")

@dp.message(F.text == "🚪 Выйти")
async def logout(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🔓 Выход выполнен.", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(AuthStates.wait_for_id)

async def main():
    await init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    print("🚀 Бот подключен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass 