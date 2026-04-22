from __future__ import annotations

import pytest

from bot.repositories.university import (
    FAQItem,
    KnowledgeChunkRecord,
    KnowledgeSearchMatch,
    OfficeLocation,
    ScheduleEntry,
    StaffContact,
    Student,
)
from bot.services.assistant import UniversityAssistant


class FakeRepository:
    def __init__(self) -> None:
        self.student = Student("1001", "Айдай Нуралиева", "ФЖИС", "CS-21", "3")
        self.schedule = [
            ScheduleEntry("Понедельник", "Программирование", "10:00", "B-201", "Жанар Абдрахманова"),
        ]
        self.faq = [
            FAQItem(1, "Есть ли общежитие?", "Да, общежитие предоставляется."),
        ]
        self.offices = [
            OfficeLocation(
                office_key="rector-reception",
                name="Приемная ректора",
                address="г. Бишкек, проспект Чынгыза Айтматова 27",
                phone="+996 (312) 21-86-59",
                email="bhu@bhu.kg",
                notes="Точный кабинет не указан.",
                aliases=("ректорат", "приемная ректора"),
            ),
            OfficeLocation(
                office_key="academic-office",
                name="Учебный отдел БГУ",
                address="г. Бишкек, проспект Чынгыза Айтматова 27",
                phone=None,
                email=None,
                notes="На официальной странице кабинет и прямые контакты не указаны.",
                aliases=("учебный отдел", "учебная часть"),
            ),
        ]
        self.staff_contacts = [
            StaffContact(
                staff_key="vice-rector-academic",
                full_name="Токтобаев Канатбек Алияскарович",
                role_title="Проректор по учебной работе",
                office_key="academic-office",
                office_name="Учебный отдел БГУ",
                office_address="г. Бишкек, проспект Чынгыза Айтматова 27",
                office_phone=None,
                office_email=None,
                phone="0312 21-87-26",
                email="ktoktobaev@bhu.kg",
                office_hours=None,
                notes="Точный кабинет на официальной странице администрации не указан.",
                aliases=("токтобаев", "учебная работа"),
            )
        ]
        self.knowledge = [
            KnowledgeSearchMatch(
                chunk=KnowledgeChunkRecord(
                    source="knowledge/bhu_contacts.md",
                    source_url="https://bhu.kg/ru/contact/",
                    title="Контакты и поступление в БГУ",
                    heading="Есть ли общежитие",
                    body="На странице контактов указано, что иногородним и иностранным студентам предлагаются общежития рядом с кампусом.",
                ),
                score=4,
            )
        ]
        self.last_preferred_sources: set[str] | None = None

    async def get_student_by_id(self, student_id: str) -> Student | None:
        return self.student if student_id == self.student.student_id else None

    async def get_schedule_for_student(self, student_id: str, day_of_week: str | None = None) -> list[ScheduleEntry]:
        if day_of_week:
            return [entry for entry in self.schedule if entry.day_of_week == day_of_week]
        return list(self.schedule)

    async def list_faq(self) -> list[FAQItem]:
        return list(self.faq)

    async def get_faq_answer(self, faq_id: int) -> FAQItem | None:
        for item in self.faq:
            if item.id == faq_id:
                return item
        return None

    async def list_offices(self) -> list[OfficeLocation]:
        return list(self.offices)

    async def get_office_by_key(self, office_key: str) -> OfficeLocation | None:
        for office in self.offices:
            if office.office_key == office_key:
                return office
        return None

    async def list_staff_contacts(self) -> list[StaffContact]:
        return list(self.staff_contacts)

    async def search_knowledge(
        self,
        question: str,
        limit: int = 3,
        preferred_sources: set[str] | None = None,
    ) -> list[KnowledgeSearchMatch]:
        self.last_preferred_sources = preferred_sources
        matches = list(self.knowledge)
        if preferred_sources:
            preferred = [match for match in matches if match.chunk.source in preferred_sources]
            others = [match for match in matches if match.chunk.source not in preferred_sources]
            matches = preferred + others
        return matches[:limit]


@pytest.mark.asyncio
async def test_schedule_question_routes_to_structured_schedule() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Какое у меня расписание на понедельник?")
    assert "Понедельник" in answer
    assert "Программирование" in answer


@pytest.mark.asyncio
async def test_profile_question_returns_full_profile() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Покажи мой профиль")
    assert "Айдай Нуралиева" in answer
    assert "Факультет: ФЖИС" in answer
    assert "Группа: CS-21" in answer


@pytest.mark.asyncio
async def test_profile_id_question_returns_only_id() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Какой у меня ID?")
    assert answer == "ID: 1001"


@pytest.mark.asyncio
async def test_profile_group_question_returns_group() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Какая у меня группа?")
    assert answer == "Группа: CS-21"


@pytest.mark.asyncio
async def test_profile_year_question_returns_course() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "На каком я курсе?")
    assert answer == "Курс: 3"


@pytest.mark.asyncio
async def test_profile_faculty_question_returns_faculty() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Какой у меня факультет?")
    assert answer == "Факультет: ФЖИС"


@pytest.mark.asyncio
async def test_schedule_question_for_today_routes_to_schedule() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Что у меня сегодня по расписанию?")
    assert "Программирование" in answer or "занятий не найдено" in answer.lower()


@pytest.mark.asyncio
async def test_staff_contact_question_uses_structured_contact() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Дай контакты проректора по учебной работе")
    assert "Токтобаев" in answer
    assert "0312 21-87-26" in answer


@pytest.mark.asyncio
async def test_location_question_falls_back_to_reception_address() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Где кабинет проректора по учебной работе?")
    assert "проспект Чынгыза Айтматова 27" in answer


@pytest.mark.asyncio
async def test_faq_match_beats_knowledge_search() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Есть ли общежитие для студентов?")
    assert "общежитие" in answer.lower()
    assert "предоставляется" in answer.lower()


@pytest.mark.asyncio
async def test_international_exchange_question_not_matched_to_dorm_faq() -> None:
    repository = FakeRepository()
    repository.knowledge = [
        KnowledgeSearchMatch(
            chunk=KnowledgeChunkRecord(
                source="knowledge/bhu_exchange.md",
                source_url="https://bhu.kg/ru/contact/",
                title="Международный обмен БГУ",
                heading="Возможности международного обмена",
                body=(
                    "Ежегодно более 500 студентов участвуют в программах обмена.\n"
                    "- Сока, Япония\n"
                    "- Гуанчжоу, Китай\n"
                    "- Сеул, Корея\n"
                    "- Питтсбург, США"
                ),
            ),
            score=5,
        )
    ]
    assistant = UniversityAssistant(repository)
    answer = await assistant.answer_question("1001", "Какие возможности международного обмена есть у студентов?")
    assert "общежитие" not in answer.lower()
    assert "сока" in answer.lower() or "обмен" in answer.lower()
    assert repository.last_preferred_sources == {
        "knowledge/bhu_exchange.md",
        "knowledge/bhu_contacts.md",
        "knowledge/bhu_faculties.md",
    }


@pytest.mark.asyncio
async def test_knowledge_question_not_stolen_by_generic_faq_terms() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Какие факультеты есть в БГУ?")
    assert "Источник:" in answer


@pytest.mark.asyncio
async def test_knowledge_fallback_returns_more_than_heading() -> None:
    repository = FakeRepository()
    repository.knowledge = [
        KnowledgeSearchMatch(
            chunk=KnowledgeChunkRecord(
                source="knowledge/bhu_programs.md",
                source_url="https://bhu.kg/ru/specialnosti/",
                title="Специальности и программы БГУ",
                heading="Факультет экологии и менеджмента",
                body=(
                    "Бакалавриат:\n"
                    "- География\n"
                    "- Менеджмент\n"
                    "- Государственное и муниципальное управление\n"
                    "- Экология и природопользование"
                ),
            ),
            score=5,
        )
    ]
    assistant = UniversityAssistant(repository)
    answer = await assistant.answer_question("1001", "Какие программы есть у факультета экологии и менеджмента?")
    assert "Бакалавриат:" in answer
    assert "- География" in answer
    assert "knowledge/bhu_programs.md" in answer


@pytest.mark.asyncio
async def test_admissions_question_prefers_knowledge_over_short_faq() -> None:
    repository = FakeRepository()
    repository.knowledge = [
        KnowledgeSearchMatch(
            chunk=KnowledgeChunkRecord(
                source="knowledge/bhu_admissions.md",
                source_url="https://bhu.kg/ru/obshhie-pravila/",
                title="Поступление в БГУ",
                heading="Какие документы нужны иностранным абитуриентам",
                body=(
                    "- свидетельство о владении языком обучения, если требуется\n"
                    "- нострифицированный аттестат или диплом\n"
                    "- медицинская справка\n"
                    "- копия паспорта"
                ),
            ),
            score=5,
        )
    ]
    assistant = UniversityAssistant(repository)
    answer = await assistant.answer_question("1001", "Какие документы нужны иностранцам?")
    assert "нострифицированный" in answer.lower()
    assert "knowledge/bhu_admissions.md" in answer


@pytest.mark.asyncio
async def test_ambiguous_dean_question_requests_faculty() -> None:
    assistant = UniversityAssistant(FakeRepository())
    answer = await assistant.answer_question("1001", "Кто декан?")
    assert "Уточните факультет" in answer
