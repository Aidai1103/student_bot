import logging

from aiogram import Bot, Dispatcher

from .config import get_settings
from .db import Database
from .handlers.user import build_router
from .repositories.university import UniversityRepository
from .services.ai import GeminiClient
from .services.assistant import UniversityAssistant
from .services.knowledge import MarkdownKnowledgeBase


async def run_polling() -> None:
    settings = get_settings()
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    db = Database(settings.require_database_url())
    await db.connect()
    await db.initialize(seed_demo_data=settings.seed_demo_data)

    repository = UniversityRepository(db.pool)
    knowledge_base = MarkdownKnowledgeBase(
        project_root=settings.project_root,
        knowledge_dir=settings.knowledge_dir,
    )
    await repository.replace_knowledge_index(knowledge_base.load_documents())
    assistant = UniversityAssistant(
        repository=repository,
        ai_client=GeminiClient(
            api_key=settings.gemini_api_key,
            model_name=settings.gemini_model,
        ),
    )

    bot = Bot(token=settings.require_bot_token())
    dp = Dispatcher()
    dp.include_router(build_router(assistant))

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        logging.info("Bot started")
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await db.close()
