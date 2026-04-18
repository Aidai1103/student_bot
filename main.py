import asyncio
import sqlite3
import logging
import httpx
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder
from aiogram.filters.callback_data import CallbackData
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

import config 

# --- НАСТРОЙКИ ИИ (ВАШ НОВЫЙ КЛЮЧ) ---
GEMINI_API_KEY = "AIzaSyBHyOX-M3oeDKagqPpvGVgAEy5Q4fPm-OI" 
# Используем v1beta и модель flash для максимальной скорости
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={GEMINI_API_KEY}"

logging.basicConfig(level=logging.INFO)
bot = Bot(token=config.TOKEN)
dp = Dispatcher()

# --- СОСТОЯНИЯ И КЛАССЫ ---
class AuthStates(StatesGroup):
    wait_for_id = State()         
    wait_for_ai_question = State() 

class FAQClick(CallbackData, prefix="faq"):
    id: int

class DayClick(CallbackData, prefix="day"):
    name: str

# --- ЛОГИКА ИИ ---
async def ask_university_ai(question):
    system_prompt = (
        "Ты — цифровой помощник учебного отдела университета. Твои знания:\n"
        "1. Допуск к защите: нужно заявление, проверка в антиплагиате (>70%), отзыв руководителя.\n"
        "2. Оформление диплома: Шрифт Times New Roman, размер 14, межстрочный интервал 1.5.\n"
        "Отвечай кратко (до 3 предложений) на русском языке. Если вопрос не про учебу — вежливо откажи."
    )
    
    payload = {
        "contents": [{
            "parts": [{
                "text": f"{system_prompt}\n\nВопрос студента: {question}"
            }]
        }]
    }
    
    async with httpx.AsyncClient() as client:
        try:
            # Экспоненциальная задержка при ошибке 429 (перегрузка)
            for attempt in range(3):
                response = await client.post(GEMINI_URL, json=payload, timeout=20.0)
                if response.status_code == 200:
                    result = response.json()
                    return result['candidates'][0]['content']['parts'][0]['text']
                elif response.status_code == 429:
                    await asyncio.sleep(2 * (attempt + 1))
                    continue
                else:
                    logging.error(f"API Error {response.status_code}: {response.text}")
                    return f"🤖 Ошибка ИИ (Код: {response.status_code}). Попробуйте позже."
            return "🤖 Сервер ИИ занят, попробуйте через минуту."
        except Exception as e:
            logging.error(f"Gemini Error: {e}")
            return "⚠️ Не удалось связаться с ИИ-модулем."

def init_db():
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS students_auth (student_id TEXT PRIMARY KEY, name TEXT)')
    cursor.execute('DELETE FROM students_auth')
    allowed_students = [("1001", "Айдай Нуралиева"), ("2002", "Алия Асыранкулова"), ("3003", "Нуржан Токтогулова")]
    cursor.executemany('INSERT OR IGNORE INTO students_auth VALUES (?, ?)', allowed_students)
    
    cursor.execute('CREATE TABLE IF NOT EXISTS faq (id INTEGER PRIMARY KEY, question TEXT, answer TEXT)')
    cursor.execute('DELETE FROM faq')
    faq_items = [
        (1, "📄 Где заказать справку?", "Заявку можно подать в Личном кабинете или в МФЦ (каб. 101)."),
        (2, "🪪 Утерян студенческий", "Обратитесь в бюро пропусков. Штраф 300 руб."),
        (3, "📅 Сроки сессии", "Зачеты с 22 декабря. Экзамены с 9 января.")
    ]
    cursor.executemany('INSERT INTO faq VALUES (?, ? , ?)', faq_items)
    
    cursor.execute('DROP TABLE IF EXISTS schedule')
    cursor.execute('CREATE TABLE IF NOT EXISTS schedule (id INTEGER PRIMARY KEY, day TEXT, lesson TEXT, time TEXT)')
    schedule_data = [(1, "Понедельник", "Программирование", "10:00"), (2, "Вторник", "Физика", "08:30")]
    cursor.executemany('INSERT INTO schedule VALUES (?, ?, ?, ?)', schedule_data)
    conn.commit()
    conn.close()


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



@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🔐 **Вход в систему**\n\nВведите ваш ID студента (1001, 2002 или 3003):")
    await state.set_state(AuthStates.wait_for_id)

@dp.message(AuthStates.wait_for_id)
async def process_auth(message: types.Message, state: FSMContext):
    student_id = message.text.strip()
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()
    cursor.execute('SELECT name FROM students_auth WHERE student_id = ?', (student_id,))
    result = cursor.fetchone()
    conn.close()
    
    if result:
        await state.update_data(name=result[0], id=student_id)
        await message.answer(f"✅ Добро пожаловать, **{result[0]}**!", reply_markup=get_main_menu(), parse_mode="Markdown")
        await state.set_state(None)
    else:
        await message.answer("❌ ID не найден. Попробуйте еще раз.")


@dp.message(F.text == "🤖 AI-помощник")
async def ai_mode_start(message: types.Message, state: FSMContext):
    await message.answer("🤖 **Режим ИИ активирован.**\nЗадайте вопрос по диплому, документам или оформлению. Чтобы выйти — нажмите любую другую кнопку меню.", parse_mode="Markdown")
    await state.set_state(AuthStates.wait_for_ai_question)

@dp.message(AuthStates.wait_for_ai_question)
async def ai_handle_question(message: types.Message, state: FSMContext):

    if message.text in ["📅 Расписание", "💬 FAQ", "👤 Профиль", "🚪 Выйти", "🔔 Напоминания"]:
        await state.set_state(None)
        
        await message.answer("🔄 Переключаюсь на основной режим...")
        return

    await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    answer = await ask_university_ai(message.text)
    await message.answer(f"🤖 {answer}")
@dp.message(F.text == "📅 Расписание")
async def show_days(message: types.Message):
    await message.answer("📅 Выберите день недели:", reply_markup=get_days_keyboard())

@dp.callback_query(DayClick.filter())
async def show_schedule_for_day(callback: types.CallbackQuery, callback_data: DayClick):
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()
    cursor.execute('SELECT lesson, time FROM schedule WHERE day = ?', (callback_data.name,))
    rows = cursor.fetchall()
    conn.close()
    text = f"📅 **{callback_data.name}:**\n" + ("\n".join([f"🔹 {r[0]} — {r[1]}" for r in rows]) if rows else "Занятий нет.")
    await callback.message.answer(text, parse_mode="Markdown")
    await callback.answer()

@dp.message(F.text == "💬 FAQ")
async def faq_menu(message: types.Message):
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()
    cursor.execute('SELECT id, question FROM faq')
    rows = cursor.fetchall()
    conn.close()
    builder = InlineKeyboardBuilder()
    for row in rows:
        builder.row(types.InlineKeyboardButton(text=row[1], callback_data=FAQClick(id=row[0]).pack()))
    await message.answer("❓ **Выберите вопрос:**", reply_markup=builder.as_markup(), parse_mode="Markdown")

@dp.callback_query(FAQClick.filter())
async def faq_answer(callback: types.CallbackQuery, callback_data: FAQClick):
    conn = sqlite3.connect('students.db')
    cursor = conn.cursor()
    cursor.execute('SELECT answer FROM faq WHERE id = ?', (callback_data.id,))
    res = cursor.fetchone()
    conn.close()
    if res: await callback.message.answer(f"✅ {res[0]}")
    await callback.answer()

@dp.message(F.text == "👤 Профиль")
async def profile(message: types.Message, state: FSMContext):
    data = await state.get_data()
    name = data.get("name", "Гость")
    await message.answer(f"👤 **Профиль:** {name}\nКурс: 4\nID: `{data.get('id', 'N/A')}`", parse_mode="Markdown")

@dp.message(F.text == "🚪 Выйти")
async def logout(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("🔓 Вы вышли.", reply_markup=types.ReplyKeyboardRemove())
    await state.set_state(AuthStates.wait_for_id)

async def main():
    init_db()
    await bot.delete_webhook(drop_pending_updates=True)
    print("🚀 Бот с ИИ запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())