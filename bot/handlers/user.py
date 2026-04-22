from __future__ import annotations

from aiogram import F, Router, types
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext

from ..keyboards import (
    BUTTON_AI,
    BUTTON_FAQ,
    BUTTON_LOGOUT,
    BUTTON_PROFILE,
    BUTTON_SCHEDULE,
    get_days_keyboard,
    get_main_menu,
)
from ..services.assistant import UniversityAssistant
from ..states import AuthStates


def build_router(assistant: UniversityAssistant) -> Router:
    router = Router()

    @router.message(Command("start"))
    async def cmd_start(message: types.Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer("🔐 Введите ваш студенческий ID:")
        await state.set_state(AuthStates.wait_for_id)

    @router.message(AuthStates.wait_for_id)
    async def process_auth(message: types.Message, state: FSMContext) -> None:
        student_id = (message.text or "").strip()
        student = await assistant.authenticate_student(student_id)
        if not student:
            await message.answer("ID не найден. Попробуйте еще раз.")
            return

        await state.update_data(student_id=student.student_id, student_name=student.full_name)
        await state.set_state(None)
        await message.answer(
            f"✅ Добро пожаловать, **{student.full_name}**!",
            parse_mode="Markdown",
            reply_markup=get_main_menu(),
        )

    @router.message(F.text == BUTTON_SCHEDULE)
    async def show_days(message: types.Message, state: FSMContext) -> None:
        if not await _is_authenticated(message, state):
            return
        await message.answer("📅 Выберите день:", reply_markup=get_days_keyboard())

    @router.callback_query(F.data.startswith("day:"))
    async def show_schedule_for_day(callback: types.CallbackQuery, state: FSMContext) -> None:
        student_id = await _get_student_id(state)
        if not student_id:
            await callback.message.answer("Сначала авторизуйтесь через /start.")
            await callback.answer()
            return

        day_of_week = callback.data.split(":", 1)[1]
        text = await assistant.get_schedule_text(student_id, day_of_week)
        await callback.message.answer(text, parse_mode="Markdown")
        await callback.answer()

    @router.message(F.text == BUTTON_FAQ)
    async def faq_menu(message: types.Message, state: FSMContext) -> None:
        if not await _is_authenticated(message, state):
            return

        keyboard = types.InlineKeyboardMarkup(
            inline_keyboard=[
                [types.InlineKeyboardButton(text=item.question, callback_data=f"faq:{item.id}")]
                for item in await assistant.get_faq_items()
            ]
        )
        await message.answer("❓ FAQ:", reply_markup=keyboard)

    @router.callback_query(F.data.startswith("faq:"))
    async def faq_answer(callback: types.CallbackQuery) -> None:
        faq_id = int(callback.data.split(":", 1)[1])
        item = await assistant.get_faq_answer(faq_id)
        if item:
            await callback.message.answer(f"✅ {item.answer}")
        await callback.answer()

    @router.message(F.text == BUTTON_PROFILE)
    async def profile(message: types.Message, state: FSMContext) -> None:
        student_id = await _get_student_id(state)
        if not student_id:
            await message.answer("Сначала авторизуйтесь через /start.")
            return
        await message.answer(await assistant.get_profile_text(student_id), parse_mode="Markdown")

    @router.message(F.text == BUTTON_AI)
    async def ai_hint(message: types.Message, state: FSMContext) -> None:
        if not await _is_authenticated(message, state):
            return
        await message.answer(
            "🤖 AI-Chatbot готов. Напишите вопрос обычным текстом. "
            "Я сначала проверю профиль, расписание, офисы и контакты, "
            "а затем базу знаний университета."
        )

    @router.message(F.text == BUTTON_LOGOUT)
    async def logout(message: types.Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer("Вы вышли из аккаунта.", reply_markup=types.ReplyKeyboardRemove())
        await message.answer("Введите ID для нового входа:")
        await state.set_state(AuthStates.wait_for_id)

    @router.message()
    async def handle_free_text(message: types.Message, state: FSMContext) -> None:
        student_id = await _get_student_id(state)
        if not student_id:
            await message.answer("Сначала авторизуйтесь через /start.")
            return

        await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
        answer = await assistant.answer_question(student_id, message.text or "")
        await message.answer(answer, parse_mode="Markdown")

    return router


async def _get_student_id(state: FSMContext) -> str | None:
    return (await state.get_data()).get("student_id")


async def _is_authenticated(message: types.Message, state: FSMContext) -> bool:
    if await _get_student_id(state):
        return True
    await message.answer("Сначала авторизуйтесь через /start.")
    return False
