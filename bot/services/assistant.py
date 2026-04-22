from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from ..repositories.university import (
    FAQItem,
    OfficeLocation,
    ScheduleEntry,
    StaffContact,
    Student,
    UniversityRepository,
)
from ..text_utils import join_non_empty, overlap_score, tokenize_text


LOGGER = logging.getLogger(__name__)

WEEKDAY_BY_INDEX = [
    "Понедельник",
    "Вторник",
    "Среда",
    "Четверг",
    "Пятница",
    "Суббота",
    "Воскресенье",
]

SCHEDULE_HINTS = {"расписан", "пар", "занят", "урок", "schedule", "classes"}
PROFILE_HINTS = {"профил", "мой id", "кто я", "my profile", "my id"}
CONTACT_HINTS = {"контакт", "телефон", "почта", "email", "mail", "связаться", "номер"}
LOCATION_HINTS = {"где", "кабинет", "офис", "адрес", "where", "office", "room", "находится"}
FAQ_STOP_TOKENS = {"есть", "какие", "какой", "что", "как", "где", "бгу", "для", "ли", "мне"}

KNOWLEDGE_TOPIC_KEYWORDS = {
    "administration": {"администрац", "ректор", "проректор", "советник", "руководств"},
    "faculties": {"факультет", "факультеты", "институт", "колледж", "подразделен", "кафедр", "декан", "деканат", "спф", "фвмо", "фжис"},
    "programs": {"программ", "специальност", "направлен", "бакалавриат", "магистратур", "профиль", "phd", "язык", "англоязыч"},
    "exchange": {"обмен", "международн", "стажиров", "мобильност", "зарубеж", "партнер", "erasmus"},
    "admissions": {"поступить", "поступлен", "абитуриент", "документ", "иностранец", "зачислен", "приемн"},
    "dormitory": {"общежит", "проживан", "кампус", "студгород"},
    "academic_office": {"учебн", "учебный", "кредит", "нагрузк", "отдел", "сесси", "экзамен"},
}

TOPIC_SOURCES = {
    "administration": {"knowledge/bhu_administration.md"},
    "faculties": {"knowledge/bhu_faculties.md"},
    "programs": {"knowledge/bhu_programs.md", "knowledge/bhu_faculties.md"},
    "exchange": {"knowledge/bhu_exchange.md", "knowledge/bhu_contacts.md", "knowledge/bhu_faculties.md"},
    "admissions": {"knowledge/bhu_admissions.md", "knowledge/bhu_contacts.md", "knowledge/bhu_student_support.md"},
    "dormitory": {"knowledge/bhu_student_support.md", "knowledge/bhu_contacts.md"},
    "academic_office": {"knowledge/bhu_academic_office.md"},
}

KNOWLEDGE_FIRST_TOPICS = {"admissions", "exchange", "programs", "faculties", "academic_office"}

FACULTY_MARKERS = (
    "факульт",
    "спф",
    "фвмо",
    "фжис",
    "экологии",
    "менеджмента",
    "русской филологии",
    "кыргызской филологии",
    "педагогического образования",
)


@dataclass(frozen=True)
class RouteDecision:
    wants_schedule: bool
    wants_profile: bool
    profile_field: str | None
    wants_contact: bool
    wants_location: bool
    knowledge_topic: str | None
    needs_faculty_clarification: bool


class UniversityAssistant:
    def __init__(
        self,
        repository: UniversityRepository,
        timezone_name: str = "Asia/Bishkek",
    ) -> None:
        self._repository = repository
        self._timezone_name = timezone_name

    async def authenticate_student(self, student_id: str) -> Student | None:
        return await self._repository.get_student_by_id(student_id)

    async def get_profile_text(self, student_id: str) -> str:
        student = await self._repository.get_student_by_id(student_id)
        if not student:
            return "Профиль не найден."

        return join_non_empty(
            (
                f"👤 **{student.full_name}**",
                f"ID: `{student.student_id}`",
                f"Факультет: {student.faculty}" if student.faculty else None,
                f"Группа: {student.group_name}" if student.group_name else None,
                f"Курс: {student.year_of_study}" if student.year_of_study else None,
            )
        )

    async def get_profile_field_text(self, student_id: str, field_name: str | None) -> str:
        if not field_name or field_name == "full":
            return await self.get_profile_text(student_id)

        student = await self._repository.get_student_by_id(student_id)
        if not student:
            return "Профиль не найден."

        field_map = {
            "id": ("ID", student.student_id),
            "group": ("Группа", student.group_name),
            "year": ("Курс", student.year_of_study),
            "faculty": ("Факультет", student.faculty),
        }
        label, value = field_map[field_name]
        if value:
            return f"{label}: {value}"
        return f"{label} в профиле пока не указан."

    async def get_schedule_text(self, student_id: str, day_of_week: str | None = None) -> str:
        entries = await self._repository.get_schedule_for_student(student_id, day_of_week)
        if not entries:
            return (
                f"На {day_of_week.lower()} занятий не найдено."
                if day_of_week
                else "Расписание пока не заполнено."
            )

        if day_of_week:
            return "\n".join([f"📅 **{day_of_week}**", *self._format_schedule_rows(entries)])

        grouped: dict[str, list[ScheduleEntry]] = {}
        for entry in entries:
            grouped.setdefault(entry.day_of_week, []).append(entry)

        parts: list[str] = []
        for day, day_entries in grouped.items():
            if parts:
                parts.append("")
            parts.append(f"📅 **{day}**")
            parts.extend(self._format_schedule_rows(day_entries))
        return "\n".join(parts)

    async def get_faq_items(self) -> list[FAQItem]:
        return await self._repository.list_faq()

    async def get_faq_answer(self, faq_id: int) -> FAQItem | None:
        return await self._repository.get_faq_answer(faq_id)

    async def answer_question(self, student_id: str, question: str) -> str:
        normalized = question.strip()
        if not normalized:
            return "Напишите вопрос текстом."

        route = self._route_question(normalized)
        LOGGER.info("question_route=%s question=%r", route, normalized)

        if route.wants_schedule:
            return await self.get_schedule_text(student_id, self._extract_day(normalized))

        if route.wants_profile:
            return await self.get_profile_field_text(student_id, route.profile_field)

        if route.needs_faculty_clarification:
            return (
                "Уточните факультет или подразделение. Например: "
                "социально-психологический факультет, ФВМО, ФЖИС или факультет экологии и менеджмента."
            )

        if route.wants_contact or route.wants_location:
            structured_answer = await self._answer_staff_or_office_question(normalized, route)
            if structured_answer:
                return structured_answer

        if route.knowledge_topic in KNOWLEDGE_FIRST_TOPICS:
            knowledge_answer = await self._answer_knowledge_question(normalized, route.knowledge_topic)
            if not knowledge_answer.startswith("Я не нашел ответ в базе знаний."):
                return knowledge_answer

        faq_answer = await self._answer_faq_question(normalized)
        if faq_answer:
            return faq_answer

        return await self._answer_knowledge_question(normalized, route.knowledge_topic)

    async def _answer_staff_or_office_question(
        self,
        question: str,
        route: RouteDecision,
    ) -> str | None:
        query_terms = tokenize_text(question)
        staff_contacts = await self._repository.list_staff_contacts()
        offices = await self._repository.list_offices()

        ranked_staff = sorted(
            (
                (self._score_staff_contact(contact, query_terms, route.wants_location), contact)
                for contact in staff_contacts
            ),
            key=lambda item: item[0],
            reverse=True,
        )
        ranked_offices = sorted(
            (
                (self._score_office(office, query_terms, route.wants_location), office)
                for office in offices
            ),
            key=lambda item: item[0],
            reverse=True,
        )

        best_staff_score, best_staff = ranked_staff[0] if ranked_staff else (0, None)
        best_office_score, best_office = ranked_offices[0] if ranked_offices else (0, None)

        if route.wants_location and best_office and best_office_score >= max(best_staff_score, 1):
            return self._format_office_answer(best_office)

        if best_staff and best_staff_score > 0:
            fallback_office = None
            if route.wants_location and not best_staff.office_address:
                fallback_office = await self._repository.get_office_by_key("rector-reception")
            return self._format_staff_answer(best_staff, route.wants_location, fallback_office)

        if best_office and best_office_score > 0:
            return self._format_office_answer(best_office)

        return None

    async def _answer_faq_question(self, question: str) -> str | None:
        query_terms = {
            term
            for term in tokenize_text(question)
            if term not in FAQ_STOP_TOKENS
        }
        if not query_terms:
            return None

        best_score = 0
        best_item: FAQItem | None = None
        best_question_score = 0
        for item in await self._repository.list_faq():
            question_score = overlap_score(query_terms, item.question)
            answer_score = overlap_score(query_terms, item.answer)
            score = question_score * 2 + answer_score
            if score > best_score:
                best_score = score
                best_item = item
                best_question_score = question_score

        if best_item and best_question_score >= 1 and best_score >= 2:
            return f"✅ **{best_item.question}**\n{best_item.answer}"
        return None

    async def _answer_knowledge_question(self, question: str, topic: str | None) -> str:
        preferred_sources = TOPIC_SOURCES.get(topic) if topic else None
        matches = await self._repository.search_knowledge(
            question,
            limit=4,
            preferred_sources=preferred_sources,
        )
        if not matches:
            return (
                "Я не нашел ответ в базе знаний. "
                "Попробуйте уточнить вопрос или добавьте информацию в Markdown-файлы."
            )

        context_parts = [
            join_non_empty(
                (
                    f"Источник: {match.chunk.source}",
                    f"URL: {match.chunk.source_url}" if match.chunk.source_url else None,
                    f"Раздел: {match.chunk.heading}",
                    match.chunk.body,
                )
            )
            for match in matches
        ]

        top = matches[0].chunk
        return join_non_empty(
            (
                f"**{top.heading}**",
                self._format_knowledge_excerpt(top.body),
                f"Источник: `{top.source}`",
            )
        )

    @staticmethod
    def _format_knowledge_excerpt(body: str, max_lines: int = 8) -> str:
        lines = [line.strip() for line in body.splitlines()]
        filtered = [line for line in lines if line]
        if not filtered:
            return ""
        return "\n".join(filtered[:max_lines])

    @staticmethod
    def _score_staff_contact(contact: StaffContact, query_terms: set[str], wants_location: bool) -> int:
        score = overlap_score(
            query_terms,
            contact.full_name,
            contact.role_title,
            contact.phone or "",
            contact.email or "",
            contact.notes or "",
            " ".join(contact.aliases),
        )
        if wants_location and contact.office_address:
            score += 2
        if "ректор" in query_terms and "ректор" in tokenize_text(contact.role_title):
            score += 1
        return score

    @staticmethod
    def _score_office(office: OfficeLocation, query_terms: set[str], wants_location: bool) -> int:
        score = overlap_score(
            query_terms,
            office.name,
            office.address or "",
            office.phone or "",
            office.email or "",
            office.notes or "",
            " ".join(office.aliases),
        )
        if wants_location and office.address:
            score += 2
        return score

    @staticmethod
    def _format_schedule_rows(entries: list[ScheduleEntry]) -> list[str]:
        rows: list[str] = []
        for entry in entries:
            parts = [f"• {entry.starts_at} — {entry.lesson_name}"]
            if entry.room:
                parts.append(f"ауд. {entry.room}")
            if entry.teacher_name:
                parts.append(entry.teacher_name)
            rows.append(", ".join(parts))
        return rows

    @staticmethod
    def _format_office_answer(office: OfficeLocation) -> str:
        return join_non_empty(
            (
                f"🏢 **{office.name}**",
                f"Адрес: {office.address}" if office.address else None,
                f"Телефон: {office.phone}" if office.phone else None,
                f"Email: {office.email}" if office.email else None,
                office.notes,
            )
        )

    @staticmethod
    def _format_staff_answer(
        contact: StaffContact,
        wants_location: bool,
        fallback_office: OfficeLocation | None,
    ) -> str:
        lines = [f"🏢 **{contact.role_title}**", contact.full_name]
        if contact.office_address:
            lines.append(f"Адрес: {contact.office_address}")
        elif wants_location and fallback_office and fallback_office.address:
            lines.append("Точный кабинет на официальной странице не указан.")
            lines.append(f"Общий адрес / приемная: {fallback_office.address}")
        elif wants_location:
            lines.append("Точный кабинет на официальной странице не указан.")

        if contact.phone:
            lines.append(f"Телефон: {contact.phone}")
        elif fallback_office and fallback_office.phone:
            lines.append(f"Телефон приемной: {fallback_office.phone}")

        if contact.email:
            lines.append(f"Email: {contact.email}")
        elif fallback_office and fallback_office.email:
            lines.append(f"Email приемной: {fallback_office.email}")

        if contact.office_hours:
            lines.append(f"Часы приема: {contact.office_hours}")
        if contact.notes and "Точный кабинет" not in contact.notes:
            lines.append(contact.notes)
        return "\n".join(lines)

    @staticmethod
    def _route_question(text: str) -> RouteDecision:
        lowered = text.lower()
        wants_schedule = any(hint in lowered for hint in SCHEDULE_HINTS)
        profile_field = UniversityAssistant._detect_profile_field(lowered)
        wants_profile = profile_field is not None or any(hint in lowered for hint in PROFILE_HINTS)
        wants_contact = any(hint in lowered for hint in CONTACT_HINTS)
        wants_location = any(hint in lowered for hint in LOCATION_HINTS)
        knowledge_topic = UniversityAssistant._detect_knowledge_topic(lowered)
        needs_faculty_clarification = "декан" in lowered and not any(
            marker in lowered
            for marker in FACULTY_MARKERS
        )
        return RouteDecision(
            wants_schedule=wants_schedule,
            wants_profile=wants_profile,
            profile_field=profile_field or ("full" if wants_profile else None),
            wants_contact=wants_contact,
            wants_location=wants_location,
            knowledge_topic=knowledge_topic,
            needs_faculty_clarification=needs_faculty_clarification,
        )

    @staticmethod
    def _detect_profile_field(text: str) -> str | None:
        profile_patterns = (
            ("full", ("кто я", "профиль", "мой профиль", "покажи мой профиль")),
            ("id", ("мой id", "какой у меня id", "мой айди", "какой у меня айди", "у меня id", "у меня айди", "student id")),
            ("group", ("какая у меня группа", "какая моя группа", "моя группа", "у меня группа")),
            ("year", ("на каком я курсе", "мой курс", "у меня курс")),
            ("faculty", ("какой у меня факультет", "какой мой факультет", "мой факультет", "у меня факультет")),
        )
        for field_name, patterns in profile_patterns:
            if any(pattern in text for pattern in patterns):
                return field_name
        return None

    @staticmethod
    def _detect_knowledge_topic(text: str) -> str | None:
        query_terms = tokenize_text(text)
        best_topic: str | None = None
        best_score = 0
        for topic, keywords in KNOWLEDGE_TOPIC_KEYWORDS.items():
            score = 0
            for term in query_terms:
                for keyword in keywords:
                    if keyword in term or term in keyword:
                        score += 1
            if score > best_score:
                best_score = score
                best_topic = topic
        return best_topic if best_score > 0 else None

    def _extract_day(self, text: str) -> str | None:
        lowered = text.lower()
        russian_days = {day.lower(): day for day in WEEKDAY_BY_INDEX}
        for lowered_day, canonical_day in russian_days.items():
            if lowered_day in lowered:
                return canonical_day

        try:
            now = datetime.now(ZoneInfo(self._timezone_name))
        except ZoneInfoNotFoundError:
            now = datetime.now()
        if "сегодня" in lowered or "today" in lowered:
            return WEEKDAY_BY_INDEX[now.weekday()]
        if "завтра" in lowered or "tomorrow" in lowered:
            return WEEKDAY_BY_INDEX[(now + timedelta(days=1)).weekday()]
        return None
