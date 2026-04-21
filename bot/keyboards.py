from aiogram import types
from aiogram.utils.keyboard import InlineKeyboardBuilder, ReplyKeyboardBuilder

BUTTON_SCHEDULE = "📅 Расписание"
BUTTON_AI = "🤖 AI-помощник"
BUTTON_FAQ = "💬 FAQ"
BUTTON_PROFILE = "👤 Профиль"
BUTTON_LOGOUT = "🚪 Выйти"

WEEKDAYS = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
]


def get_main_menu() -> types.ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        types.KeyboardButton(text=BUTTON_SCHEDULE),
        types.KeyboardButton(text=BUTTON_AI),
    )
    builder.row(
        types.KeyboardButton(text=BUTTON_FAQ),
        types.KeyboardButton(text=BUTTON_PROFILE),
    )
    builder.row(types.KeyboardButton(text=BUTTON_LOGOUT))
    return builder.as_markup(resize_keyboard=True)


def get_days_keyboard() -> types.InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for day in WEEKDAYS:
        builder.button(text=day, callback_data=f"day:{day}")
    builder.adjust(2)
    return builder.as_markup()
