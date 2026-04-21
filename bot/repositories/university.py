from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Awaitable, Callable, TypeVar

import asyncpg

from ..services.knowledge import ParsedKnowledgeDocument
from ..text_utils import overlap_score, tokenize_text

KNOWLEDGE_QUERY_STOP_TOKENS = {"есть", "какие", "какой", "что", "как", "где", "бгу", "для", "ли"}
LOGGER = logging.getLogger(__name__)
T = TypeVar("T")


@dataclass(frozen=True)
class Student:
    student_id: str
    full_name: str
    faculty: str | None
    group_name: str | None
    year_of_study: str | None


@dataclass(frozen=True)
class ScheduleEntry:
    day_of_week: str
    lesson_name: str
    starts_at: str
    room: str | None
    teacher_name: str | None


@dataclass(frozen=True)
class FAQItem:
    id: int
    question: str
    answer: str


@dataclass(frozen=True)
class OfficeLocation:
    office_key: str
    name: str
    address: str | None
    phone: str | None
    email: str | None
    notes: str | None
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class StaffContact:
    staff_key: str
    full_name: str
    role_title: str
    office_key: str | None
    office_name: str | None
    office_address: str | None
    office_phone: str | None
    office_email: str | None
    phone: str | None
    email: str | None
    office_hours: str | None
    notes: str | None
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class KnowledgeChunkRecord:
    source: str
    source_url: str | None
    title: str
    heading: str
    body: str


@dataclass(frozen=True)
class KnowledgeSearchMatch:
    chunk: KnowledgeChunkRecord
    score: int


class UniversityRepository:
    def __init__(self, pool: asyncpg.Pool | None) -> None:
        if pool is None:
            raise RuntimeError("Database pool is required.")
        self.pool = pool

    async def _with_connection_retry(
        self,
        operation_name: str,
        operation: Callable[[asyncpg.Connection], Awaitable[T]],
    ) -> T:
        last_error: Exception | None = None
        for attempt in range(2):
            try:
                async with self.pool.acquire() as conn:
                    return await operation(conn)
            except (
                asyncpg.PostgresConnectionError,
                asyncpg.InterfaceError,
                ConnectionResetError,
                OSError,
            ) as exc:
                last_error = exc
                if attempt == 1:
                    break
                LOGGER.warning(
                    "Database operation failed, retrying with a fresh connection: op=%s error=%s",
                    operation_name,
                    exc.__class__.__name__,
                )
                await self.pool.expire_connections()
        assert last_error is not None
        raise last_error

    async def get_student_by_id(self, student_id: str) -> Student | None:
        query = """
            SELECT student_id, full_name, faculty, group_name, year_of_study
            FROM students
            WHERE student_id = $1
        """
        row = await self._with_connection_retry(
            "get_student_by_id",
            lambda conn: conn.fetchrow(query, student_id),
        )
        return Student(**dict(row)) if row else None

    async def get_schedule_for_student(
        self,
        student_id: str,
        day_of_week: str | None = None,
    ) -> list[ScheduleEntry]:
        query = """
            SELECT day_of_week, lesson_name, starts_at, room, teacher_name
            FROM student_schedules
            WHERE student_id = $1
        """
        args: list[str] = [student_id]
        if day_of_week:
            query += " AND day_of_week = $2"
            args.append(day_of_week)
        query += " ORDER BY day_of_week, starts_at"

        rows = await self._with_connection_retry(
            "get_schedule_for_student",
            lambda conn: conn.fetch(query, *args),
        )
        return [ScheduleEntry(**dict(row)) for row in rows]

    async def list_faq(self) -> list[FAQItem]:
        rows = await self._with_connection_retry(
            "list_faq",
            lambda conn: conn.fetch("SELECT id, question, answer FROM faq ORDER BY id"),
        )
        return [FAQItem(**dict(row)) for row in rows]

    async def get_faq_answer(self, faq_id: int) -> FAQItem | None:
        row = await self._with_connection_retry(
            "get_faq_answer",
            lambda conn: conn.fetchrow(
                "SELECT id, question, answer FROM faq WHERE id = $1",
                faq_id,
            ),
        )
        return FAQItem(**dict(row)) if row else None

    async def list_offices(self) -> list[OfficeLocation]:
        query = """
            SELECT
                o.office_key,
                o.name,
                o.address,
                o.phone,
                o.email,
                o.notes,
                COALESCE(array_remove(array_agg(oa.alias), NULL), ARRAY[]::text[]) AS aliases
            FROM offices o
            LEFT JOIN office_aliases oa ON oa.office_key = o.office_key
            GROUP BY o.office_key, o.name, o.address, o.phone, o.email, o.notes
            ORDER BY o.name
        """
        rows = await self._with_connection_retry(
            "list_offices",
            lambda conn: conn.fetch(query),
        )
        return [
            OfficeLocation(
                office_key=row["office_key"],
                name=row["name"],
                address=row["address"],
                phone=row["phone"],
                email=row["email"],
                notes=row["notes"],
                aliases=tuple(row["aliases"] or ()),
            )
            for row in rows
        ]

    async def get_office_by_key(self, office_key: str) -> OfficeLocation | None:
        offices = await self.list_offices()
        for office in offices:
            if office.office_key == office_key:
                return office
        return None

    async def list_staff_contacts(self) -> list[StaffContact]:
        query = """
            SELECT
                sc.staff_key,
                sc.full_name,
                sc.role_title,
                sc.office_key,
                o.name AS office_name,
                o.address AS office_address,
                o.phone AS office_phone,
                o.email AS office_email,
                sc.phone,
                sc.email,
                sc.office_hours,
                sc.notes,
                COALESCE(array_remove(array_agg(sca.alias), NULL), ARRAY[]::text[]) AS aliases
            FROM staff_contacts sc
            LEFT JOIN offices o ON o.office_key = sc.office_key
            LEFT JOIN staff_contact_aliases sca ON sca.staff_key = sc.staff_key
            GROUP BY
                sc.staff_key, sc.full_name, sc.role_title, sc.office_key,
                o.name, o.address, o.phone, o.email, sc.phone, sc.email, sc.office_hours, sc.notes
            ORDER BY sc.role_title, sc.full_name
        """
        rows = await self._with_connection_retry(
            "list_staff_contacts",
            lambda conn: conn.fetch(query),
        )
        return [
            StaffContact(
                staff_key=row["staff_key"],
                full_name=row["full_name"],
                role_title=row["role_title"],
                office_key=row["office_key"],
                office_name=row["office_name"],
                office_address=row["office_address"],
                office_phone=row["office_phone"],
                office_email=row["office_email"],
                phone=row["phone"],
                email=row["email"],
                office_hours=row["office_hours"],
                notes=row["notes"],
                aliases=tuple(row["aliases"] or ()),
            )
            for row in rows
        ]

    async def replace_knowledge_index(self, documents: list[ParsedKnowledgeDocument]) -> None:
        async with self.pool.acquire() as conn:
            async with conn.transaction():
                doc_keys = [document.doc_key for document in documents]
                if doc_keys:
                    await conn.execute(
                        """
                        DELETE FROM knowledge_documents
                        WHERE doc_key <> ALL($1::text[])
                        """,
                        doc_keys,
                    )
                else:
                    await conn.execute("DELETE FROM knowledge_documents")

                for document in documents:
                    doc_id = await conn.fetchval(
                        """
                        INSERT INTO knowledge_documents (doc_key, title, source_url, checksum)
                        VALUES ($1, $2, $3, $4)
                        ON CONFLICT (doc_key) DO UPDATE SET
                            title = EXCLUDED.title,
                            source_url = EXCLUDED.source_url,
                            checksum = EXCLUDED.checksum
                        RETURNING id
                        """,
                        document.doc_key,
                        document.title,
                        document.source_url,
                        document.checksum,
                    )
                    await conn.execute(
                        "DELETE FROM knowledge_chunks WHERE document_id = $1",
                        doc_id,
                    )
                    if not document.chunks:
                        continue
                    await conn.executemany(
                        """
                        INSERT INTO knowledge_chunks (document_id, chunk_index, heading, body, search_text)
                        VALUES ($1, $2, $3, $4, $5)
                        """,
                        [
                            (
                                doc_id,
                                index,
                                chunk.heading,
                                chunk.body,
                                chunk.search_text,
                            )
                            for index, chunk in enumerate(document.chunks)
                        ],
                    )

    async def search_knowledge(
        self,
        question: str,
        limit: int = 3,
        preferred_sources: set[str] | None = None,
    ) -> list[KnowledgeSearchMatch]:
        query_terms = {
            term
            for term in tokenize_text(question)
            if term not in KNOWLEDGE_QUERY_STOP_TOKENS
        }
        if not query_terms:
            return []

        query = """
            SELECT
                kd.doc_key AS source,
                kd.source_url,
                kd.title,
                kc.heading,
                kc.body
            FROM knowledge_chunks kc
            JOIN knowledge_documents kd ON kd.id = kc.document_id
        """
        rows = await self._with_connection_retry(
            "search_knowledge",
            lambda conn: conn.fetch(query),
        )

        matches: list[KnowledgeSearchMatch] = []
        for row in rows:
            score = overlap_score(
                query_terms,
                row["title"],
                row["heading"],
                row["body"],
            )
            if preferred_sources and row["source"] in preferred_sources:
                score += 3
            if score <= 0:
                continue
            matches.append(
                KnowledgeSearchMatch(
                    chunk=KnowledgeChunkRecord(
                        source=row["source"],
                        source_url=row["source_url"],
                        title=row["title"],
                        heading=row["heading"],
                        body=row["body"],
                    ),
                    score=score,
                )
            )
        matches.sort(key=lambda item: item.score, reverse=True)
        return matches[:limit]
