# How Does It Work

This file explains how the bot knows how to answer a question.

## High-Level Flow

When a user sends a message, the bot does not answer everything the same way.
It routes the message through several layers:

1. student-specific data
2. structured university contacts and offices
3. FAQ answers
4. Markdown knowledge base retrieval
5. optional Gemini formatting layer

The main routing logic lives in [bot/services/assistant.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/assistant.py).

## 1. Authentication And Student Context

The bot starts with `/start` and asks the user for a student ID.

After login, it stores the student ID in Telegram FSM state and uses that ID to answer personalized questions such as:

- profile
- faculty
- group
- year of study
- schedule

Student-related data comes from the database tables behind [bot/repositories/university.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/repositories/university.py).

## 2. Structured Answers First

For some questions, the bot should not guess and should not rely on AI.
These questions are answered from structured database records first.

Examples:

- `Какое у меня расписание на понедельник?`
- `Дай контакты проректора по учебной работе`
- `Где находится учебный отдел?`
- `Какой телефон у ректора?`

These answers come from tables such as:

- `students`
- `student_schedules`
- `faq`
- `offices`
- `staff_contacts`

This is the most reliable path because the answer is pulled from stored records.

## 3. Intent Routing

The bot checks the user text for hints and categories.

It looks for patterns such as:

- schedule-related words
- profile-related words
- contact-related words
- location-related words
- faculty/program/admission/exchange/student-support words

Based on that, it builds a route decision.

Examples:

- schedule question -> schedule path
- staff contact question -> staff/office path
- dean question without faculty name -> ask for clarification
- admission or exchange question -> prefer knowledge-base retrieval

## 4. FAQ Layer

Short and common questions may be answered from the FAQ table.

Examples:

- `Есть ли общежитие?`
- `Где заказать справку?`
- `Как восстановить пароль от учебной почты?`

The bot matches question terms against FAQ questions and answers, but it is stricter now so unrelated topics do not accidentally match.

## 5. Markdown Knowledge Base

For broader university questions, the bot uses Markdown files from [knowledge](C:/Users/nxnine/devx/BGU/projects/student_bot/knowledge).

Examples:

- admissions
- international exchange
- student support
- faculties
- specialties and programs
- academic office functions

The knowledge loader is in [bot/services/knowledge.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/knowledge.py).

What happens:

1. Markdown files are read from the `knowledge` folder.
2. Each file is split into chunks by headings.
3. Each chunk is stored in PostgreSQL as indexed knowledge text.
4. At question time, the bot searches for overlapping terms in those chunks.
5. Topic-specific files are preferred when the route is clear.

Examples:

- exchange question -> prefer `knowledge/bhu_exchange.md`
- admission question -> prefer `knowledge/bhu_admissions.md`
- academic office question -> prefer `knowledge/bhu_academic_office.md`

## 6. Optional AI Layer

If `GEMINI_API_KEY` is configured and valid, the bot can send the retrieved context to Gemini.

Gemini does not answer from the open internet here.
It only receives the question plus the retrieved local context from the database.

That means the intended flow is:

1. retrieve relevant university knowledge
2. pass only that context to Gemini
3. let Gemini phrase a short natural answer

If Gemini is unavailable or the key is invalid, the bot falls back to the local answer path.

## 7. Why Some Answers Are Better Without AI

Some questions are better handled by structured data, not by a language model.

Examples:

- schedule
- teacher/staff contacts
- official phone numbers
- office addresses
- known dean or faculty contact details

The reason is simple: these answers should be exact and reproducible.

## 8. What Happens During `python database.py`

When you run:

```powershell
python database.py
```

the project:

- creates or updates the schema
- seeds demo data for students, schedules, FAQ, offices, and staff
- loads Markdown files from the knowledge directory
- writes knowledge documents and chunks into PostgreSQL

That is why you should run `python database.py` after:

- changing seed data
- editing knowledge files
- adding new `.md` knowledge documents

## 9. Limits

The bot only knows:

- what is in the PostgreSQL database
- what is inside the Markdown knowledge files
- what can be inferred safely from that stored data

It does not live-browse the university website during each Telegram message.

If the information is missing from the local database and Markdown files, the bot may say it could not find the answer.

## 10. Main Files

- [bot/services/assistant.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/assistant.py): routing and answer selection
- [bot/repositories/university.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/repositories/university.py): DB read/write layer
- [bot/services/knowledge.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/knowledge.py): Markdown parsing and chunking
- [bot/services/ai.py](C:/Users/nxnine/devx/BGU/projects/student_bot/bot/services/ai.py): optional Gemini integration
- [database.py](C:/Users/nxnine/devx/BGU/projects/student_bot/database.py): schema init and reindexing
- [Qeustions.md](C:/Users/nxnine/devx/BGU/projects/student_bot/Qeustions.md): example questions the bot can answer
