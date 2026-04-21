# BGU Student Bot

Telegram bot for university students. It can answer:

- student-specific questions such as profile and schedule
- structured university questions such as staff contacts and office locations
- knowledge-base questions from Markdown files in [knowledge](C:/Users/nxnine/devx/BGU/projects/student_bot/knowledge)
- optional AI-formatted answers when a valid Gemini API key is configured

## Documentation

- [Qeustions.md](C:/Users/nxnine/devx/BGU/projects/student_bot/Qeustions.md): catalog of example questions the bot can answer
- [How does it work.md](</C:/Users/nxnine/devx/BGU/projects/student_bot/How does it work.md>): explanation of how the bot chooses and builds answers

## Requirements

- Python 3.11+
- PostgreSQL database
- Telegram bot token from BotFather
- Optional: Gemini API key

## Quick Start

1. Create a virtual environment:

```powershell
python -m venv .venv
```

2. Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

3. Install dependencies:

```powershell
pip install -r requirements.txt
```

4. Copy the example env file:

```powershell
Copy-Item .env.example .env.local
```

5. Edit [\.env.local](C:/Users/nxnine/devx/BGU/projects/student_bot/.env.local) and set your values.

Minimal example:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token_here
DATABASE_URL=postgresql://username:password@host:5432/dbname
KNOWLEDGE_DIR=knowledge
LOG_LEVEL=INFO
SEED_DEMO_DATA=true
```

Optional Gemini settings:

```env
GEMINI_API_KEY=your_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
```

If you do not want AI responses, leave `GEMINI_API_KEY` empty or remove it.

## Add Your Own Telegram Bot Token

1. Open Telegram and start a chat with [@BotFather](https://t.me/BotFather).
2. Run `/newbot`.
3. Choose a bot name and username.
4. BotFather will give you a token.
5. Put that token into [\.env.local](C:/Users/nxnine/devx/BGU/projects/student_bot/.env.local):

```env
TELEGRAM_BOT_TOKEN=123456789:your_real_token_here
```

Do not commit your real token into git.

## Database Setup

This project uses PostgreSQL through `DATABASE_URL`.

Initialize the schema, seed demo data, and index the Markdown knowledge files:

```powershell
python database.py
```

That command will:

- create/update the database schema
- seed demo students, schedules, FAQ, offices, and contacts
- read Markdown files from [knowledge](C:/Users/nxnine/devx/BGU/projects/student_bot/knowledge)
- store knowledge chunks in the database for retrieval

## Run The Bot

Start polling:

```powershell
python main.py
```

When the bot is running:

1. Open your bot in Telegram.
2. Send `/start`.
3. Log in with one of the demo student IDs: `1001`, `2002`, or `3003`

## Example Questions

You can test with questions like:

- `Какое у меня расписание на понедельник?`
- `Покажи мой профиль`
- `Дай контакты проректора по учебной работе`
- `Где находится учебный отдел?`
- `Какие документы нужны иностранцам?`
- `Какие возможности международного обмена есть у студентов?`
- `Есть ли общежитие?`
- `Кто декан социально-психологического факультета?`

For a longer question list, see [Qeustions.md](C:/Users/nxnine/devx/BGU/projects/student_bot/Qeustions.md).

## Add More Knowledge

Add or edit `.md` files inside [knowledge](C:/Users/nxnine/devx/BGU/projects/student_bot/knowledge), then reindex:

```powershell
python database.py
```

## Run Tests

```powershell
python -m pytest -q
```

## Project Structure

- [main.py](C:/Users/nxnine/devx/BGU/projects/student_bot/main.py): bot entrypoint
- [database.py](C:/Users/nxnine/devx/BGU/projects/student_bot/database.py): schema init and knowledge indexing
- [bot/app.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/app.py): application wiring
- [bot/handlers/user.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/handlers/user.py): Telegram handlers
- [bot/services/assistant.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/assistant.py): routing and answer logic
- [bot/services/knowledge.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/knowledge.py): Markdown parsing
- [bot/repositories/university.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/repositories/university.py): database access
- [knowledge](C:/Users/nxnine/devx/BGU/projects/student_bot/knowledge): knowledge base documents
- [tests](C:/Users/nxnine/devx/BGU/projects/student_bot/tests): automated tests

## Notes

- If PostgreSQL connections drop, restart the bot and verify `DATABASE_URL`.
- If Gemini returns `401`, `403`, or `429`, the bot falls back to local DB/Markdown answers.
- After changing knowledge files or seed data, run `python database.py` again.
