from __future__ import annotations

import asyncpg


class Database:
    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self.pool: asyncpg.Pool | None = None

    async def connect(self) -> None:
        if self.pool is None:
            self.pool = await asyncpg.create_pool(
                self._database_url,
                min_size=1,
                max_size=5,
                command_timeout=30,
                max_inactive_connection_lifetime=30,
            )

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    async def initialize(self, seed_demo_data: bool = True) -> None:
        if self.pool is None:
            raise RuntimeError("Database pool is not initialized.")

        async with self.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS students (
                        student_id TEXT PRIMARY KEY,
                        full_name TEXT NOT NULL,
                        faculty TEXT,
                        group_name TEXT,
                        year_of_study TEXT
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS student_schedules (
                        id BIGSERIAL PRIMARY KEY,
                        student_id TEXT NOT NULL REFERENCES students(student_id) ON DELETE CASCADE,
                        day_of_week TEXT NOT NULL,
                        lesson_name TEXT NOT NULL,
                        starts_at TEXT NOT NULL,
                        room TEXT,
                        teacher_name TEXT,
                        UNIQUE(student_id, day_of_week, starts_at, lesson_name)
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS faq (
                        id BIGSERIAL PRIMARY KEY,
                        question TEXT NOT NULL UNIQUE,
                        answer TEXT NOT NULL
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS offices (
                        office_key TEXT PRIMARY KEY,
                        name TEXT NOT NULL,
                        address TEXT,
                        phone TEXT,
                        email TEXT,
                        notes TEXT
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS office_aliases (
                        office_key TEXT NOT NULL REFERENCES offices(office_key) ON DELETE CASCADE,
                        alias TEXT NOT NULL,
                        PRIMARY KEY (office_key, alias)
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS staff_contacts (
                        staff_key TEXT PRIMARY KEY,
                        full_name TEXT NOT NULL,
                        role_title TEXT NOT NULL,
                        office_key TEXT REFERENCES offices(office_key) ON DELETE SET NULL,
                        phone TEXT,
                        email TEXT,
                        office_hours TEXT,
                        notes TEXT
                    )
                    """
                )
                await conn.execute(
                    """
                    ALTER TABLE staff_contacts
                    ADD COLUMN IF NOT EXISTS office_key TEXT
                    """
                )
                await conn.execute(
                    """
                    ALTER TABLE staff_contacts
                    ADD COLUMN IF NOT EXISTS notes TEXT
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS staff_contact_aliases (
                        staff_key TEXT NOT NULL REFERENCES staff_contacts(staff_key) ON DELETE CASCADE,
                        alias TEXT NOT NULL,
                        PRIMARY KEY (staff_key, alias)
                    )
                    """
                )
                await conn.execute(
                    """
                    DO $$
                    BEGIN
                        IF NOT EXISTS (
                            SELECT 1
                            FROM pg_constraint
                            WHERE conname = 'staff_contacts_office_key_fkey'
                        ) THEN
                            ALTER TABLE staff_contacts
                            ADD CONSTRAINT staff_contacts_office_key_fkey
                            FOREIGN KEY (office_key) REFERENCES offices(office_key) ON DELETE SET NULL;
                        END IF;
                    END $$;
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS knowledge_documents (
                        id BIGSERIAL PRIMARY KEY,
                        doc_key TEXT NOT NULL UNIQUE,
                        title TEXT NOT NULL,
                        source_url TEXT,
                        checksum TEXT NOT NULL
                    )
                    """
                )
                await conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS knowledge_chunks (
                        id BIGSERIAL PRIMARY KEY,
                        document_id BIGINT NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
                        chunk_index INTEGER NOT NULL,
                        heading TEXT NOT NULL,
                        body TEXT NOT NULL,
                        search_text TEXT NOT NULL,
                        UNIQUE(document_id, chunk_index)
                    )
                    """
                )

                if seed_demo_data:
                    await self._seed_demo_data(conn)

    async def _seed_demo_data(self, conn: asyncpg.Connection) -> None:
        students = [
            ("1001", "Айдай Нуралиева", "Факультет журналистики и информационных систем", "CS-21", "3"),
            ("2002", "Алия Асыранкулова", "Факультет журналистики и информационных систем", "CS-22", "2"),
            ("3003", "Нуржан Токтогулов", "Факультет востоковедения и международных отношений", "KR-21", "3"),
        ]
        await conn.executemany(
            """
            INSERT INTO students (student_id, full_name, faculty, group_name, year_of_study)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (student_id) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                faculty = EXCLUDED.faculty,
                group_name = EXCLUDED.group_name,
                year_of_study = EXCLUDED.year_of_study
            """,
            students,
        )

        schedules = [
            ("1001", "Понедельник", "Программирование", "10:00", "B-201", "Жанар Абдрахманова"),
            ("1001", "Вторник", "Физика", "08:30", "A-104", "Ерлан Садыков"),
            ("1001", "Среда", "Базы данных", "12:00", "C-301", "Нурбек Иманов"),
            ("2002", "Понедельник", "Базы данных", "09:00", "C-301", "Нурбек Иманов"),
            ("2002", "Среда", "Алгоритмы", "13:30", "C-302", "Нурбек Иманов"),
            ("3003", "Понедельник", "Корейский язык", "11:30", "K-210", "Ким Со Ён"),
            ("3003", "Пятница", "Объектно-ориентированное программирование", "13:00", "IT-101", "Тимур Осмонов"),
        ]
        await conn.executemany(
            """
            INSERT INTO student_schedules (
                student_id, day_of_week, lesson_name, starts_at, room, teacher_name
            )
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (student_id, day_of_week, starts_at, lesson_name) DO UPDATE SET
                room = EXCLUDED.room,
                teacher_name = EXCLUDED.teacher_name
            """,
            schedules,
        )

        faq_items = [
            ("Где заказать справку?", "Подайте заявку через деканат или студенческий сервисный центр."),
            ("Как восстановить пароль от учебной почты?", "Обратитесь в IT-отдел или службу цифровой поддержки."),
            ("Есть ли общежитие?", "Да, БГУ сообщает, что иногородним и иностранным студентам предоставляются общежития рядом с кампусом."),
            ("Какие документы нужны иностранцам?", "Обычно нужны копия паспорта, медицинская справка, нострифицированный аттестат или диплом и, при необходимости, подтверждение владения языком обучения."),
        ]
        await conn.executemany(
            """
            INSERT INTO faq (question, answer)
            VALUES ($1, $2)
            ON CONFLICT (question) DO UPDATE SET
                answer = EXCLUDED.answer
            """,
            faq_items,
        )

        offices = [
            (
                "main-campus",
                "Главный корпус БГУ",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                "+996 (312) 54-32-21",
                "bhu@bhu.kg",
                "Общий адрес и центральные контакты университета.",
            ),
            (
                "rector-reception",
                "Приемная ректора",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                "+996 (312) 21-86-59",
                "bhu@bhu.kg",
                "На официальной странице администрации точный кабинет не указан.",
            ),
            (
                "college-office",
                "Колледж БГУ",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                "+996 (312) 42-47-54",
                "bhu@bhu.kg",
                None,
            ),
            (
                "indo-office",
                "ИНДО",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                "+996 (312) 54-32-31",
                "bhu@bhu.kg",
                "ИНДО указан в официальных контактах БГУ.",
            ),
            (
                "spf-office",
                "Социально-психологический факультет",
                "г. Бишкек, улица Карасаева 10, 2-й корпус БГУ",
                "+996 (312) 53-02-94",
                "dekanat.spf@bhu.kg",
                "Контакты факультета опубликованы на официальной странице СПФ.",
            ),
            (
                "fvmo-office",
                "Факультет востоковедения и международных отношений",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                None,
                "fvmo@bhu.kg",
                "Для факультета на официальной странице указан email, но без отдельного кабинета.",
            ),
            (
                "academic-office",
                "Учебный отдел БГУ",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                None,
                None,
                "Официальное положение об учебном отделе описывает функции отдела, но не указывает кабинет, прямой телефон или email.",
            ),
            (
                "international-office",
                "Отдел международных связей / ОМС",
                "г. Бишкек, проспект Чынгыза Айтматова 27",
                None,
                "jabdyldabekova@bhu.kg",
                "По визовым вопросам документы принимаются через консульский сектор ОМС, кабинет 213 главного корпуса.",
            ),
        ]
        await conn.executemany(
            """
            INSERT INTO offices (office_key, name, address, phone, email, notes)
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (office_key) DO UPDATE SET
                name = EXCLUDED.name,
                address = EXCLUDED.address,
                phone = EXCLUDED.phone,
                email = EXCLUDED.email,
                notes = EXCLUDED.notes
            """,
            offices,
        )

        await conn.execute("DELETE FROM office_aliases")
        office_aliases = [
            ("main-campus", "главный корпус"),
            ("main-campus", "адрес бгу"),
            ("main-campus", "университет"),
            ("rector-reception", "приемная ректора"),
            ("rector-reception", "ректорат"),
            ("rector-reception", "приемная"),
            ("college-office", "колледж"),
            ("college-office", "колледж бгу"),
            ("indo-office", "индо"),
            ("indo-office", "институт непрерывного дистанционного образования"),
            ("spf-office", "социально-психологический факультет"),
            ("spf-office", "спф"),
            ("fvmo-office", "фвмо"),
            ("fvmo-office", "факультет востоковедения"),
            ("fvmo-office", "международных отношений"),
            ("academic-office", "учебный отдел"),
            ("academic-office", "учебная часть"),
            ("international-office", "омс"),
            ("international-office", "отдел международных связей"),
            ("international-office", "международный отдел"),
            ("international-office", "визовая поддержка"),
        ]
        await conn.executemany(
            """
            INSERT INTO office_aliases (office_key, alias)
            VALUES ($1, $2)
            ON CONFLICT DO NOTHING
            """,
            office_aliases,
        )

        staff_contacts = [
            (
                "rector",
                "Дылдаев Мирлан Муктарович",
                "Ректор БГУ",
                "rector-reception",
                "0312 21-86-59",
                "bhu@bhu.kg",
                None,
                "Официальная страница администрации указывает контакт ректора, но не указывает точный кабинет.",
            ),
            (
                "vice-rector-academic",
                "Токтобаев Канатбек Алияскарович",
                "Проректор по учебной работе",
                "academic-office",
                "0312 21-87-26",
                "ktoktobaev@bhu.kg",
                None,
                "Точный кабинет на странице администрации не указан.",
            ),
            (
                "vice-rector-science",
                "Мурзахметова Гульнара Мурзалиевна",
                "Проректор по научной работе",
                None,
                "0312 21-87-11",
                "gmurzahmetova@bhu.kg",
                None,
                "Точный кабинет на странице администрации не указан.",
            ),
            (
                "vice-rector-state-language",
                "Артыкова Жамал Абдисаламовна",
                "Проректор по государственному языку и внеучебной работе",
                None,
                "0312 54-32-20",
                "zhartykova@bhu.kg",
                None,
                "Точный кабинет на странице администрации не указан.",
            ),
            (
                "vice-rector-international",
                "Тологонов Фархад Тологонович",
                "Проректор по международным связям и инвестициям",
                "international-office",
                "0312 54-21-86",
                "ftologonov@bhu.kg",
                None,
                "Точный кабинет на странице администрации не указан.",
            ),
            (
                "vice-rector-admin-legal-economic",
                "Адилет Абжалбек уулу",
                "Проректор по административно-правовой и экономической работе",
                None,
                "0312 21-88-75",
                "bhu@bhu.kg",
                None,
                "Точный кабинет на странице администрации не указан.",
            ),
            (
                "rector-advisor",
                "Дуулат Шерик уулу",
                "Советник ректора",
                "rector-reception",
                "0312 21-86-59",
                "bhu@bhu.kg",
                None,
                None,
            ),
        ]
        await conn.executemany(
            """
            INSERT INTO staff_contacts (
                staff_key, full_name, role_title, office_key, phone, email, office_hours, notes
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (staff_key) DO UPDATE SET
                full_name = EXCLUDED.full_name,
                role_title = EXCLUDED.role_title,
                office_key = EXCLUDED.office_key,
                phone = EXCLUDED.phone,
                email = EXCLUDED.email,
                office_hours = EXCLUDED.office_hours,
                notes = EXCLUDED.notes
            """,
            staff_contacts,
        )
        await conn.execute(
            """
            DELETE FROM staff_contacts
            WHERE staff_key <> ALL($1::text[])
            """,
            [item[0] for item in staff_contacts],
        )

        await conn.execute("DELETE FROM staff_contact_aliases")
        staff_aliases = [
            ("rector", "ректор"),
            ("rector", "дылдаев"),
            ("rector", "мирлан дылдаев"),
            ("vice-rector-academic", "проректор по учебной работе"),
            ("vice-rector-academic", "учебная работа"),
            ("vice-rector-academic", "токтобаев"),
            ("vice-rector-science", "проректор по научной работе"),
            ("vice-rector-science", "научная работа"),
            ("vice-rector-science", "мурзахметова"),
            ("vice-rector-state-language", "государственный язык"),
            ("vice-rector-state-language", "внеучебная работа"),
            ("vice-rector-state-language", "артыкова"),
            ("vice-rector-international", "международные связи"),
            ("vice-rector-international", "инвестиции"),
            ("vice-rector-international", "тологонов"),
            ("vice-rector-admin-legal-economic", "административно правовая"),
            ("vice-rector-admin-legal-economic", "экономическая работа"),
            ("vice-rector-admin-legal-economic", "адилет"),
            ("rector-advisor", "советник ректора"),
            ("rector-advisor", "дуулат"),
        ]
        await conn.executemany(
            """
            INSERT INTO staff_contact_aliases (staff_key, alias)
            VALUES ($1, $2)
            ON CONFLICT DO NOTHING
            """,
            staff_aliases,
        )
