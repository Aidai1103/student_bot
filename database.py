import asyncio

from bot.config import get_settings
from bot.db import Database
from bot.repositories.university import UniversityRepository
from bot.services.knowledge import MarkdownKnowledgeBase


async def init_database() -> None:
    settings = get_settings()
    database_url = settings.require_database_url()
    db = Database(database_url)

    await db.connect()
    try:
        await db.initialize(seed_demo_data=settings.seed_demo_data)
        repository = UniversityRepository(db.pool)
        knowledge_base = MarkdownKnowledgeBase(
            project_root=settings.project_root,
            knowledge_dir=settings.knowledge_dir,
        )
        await repository.replace_knowledge_index(knowledge_base.load_documents())
    finally:
        await db.close()


if __name__ == "__main__":
    asyncio.run(init_database())
