from bot.config import Settings, get_settings

settings: Settings = get_settings()

TOKEN = settings.bot_token or ""
DATABASE_URL = settings.database_url or ""
GEMINI_API_KEY = settings.gemini_api_key or ""
