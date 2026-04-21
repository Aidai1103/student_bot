from __future__ import annotations

import asyncpg
import pytest

from bot.repositories.university import UniversityRepository


class _AcquireContext:
    def __init__(self, connection: object) -> None:
        self._connection = connection

    async def __aenter__(self) -> object:
        return self._connection

    async def __aexit__(self, exc_type, exc, tb) -> bool:
        return False


class FailingConnection:
    async def fetch(self, query: str, *args):
        raise asyncpg.exceptions.ConnectionDoesNotExistError("connection dropped")


class HealthyConnection:
    async def fetch(self, query: str, *args):
        return [
            {
                "source": "knowledge/bhu_admissions.md",
                "source_url": "https://bhu.kg/ru/obshhie-pravila/",
                "title": "Поступление в БГУ",
                "heading": "Какие документы нужны иностранным абитуриентам",
                "body": "копия паспорта\nмедицинская справка",
            }
        ]


class FakePool:
    def __init__(self) -> None:
        self._connections = [FailingConnection(), HealthyConnection()]
        self.expire_calls = 0

    def acquire(self) -> _AcquireContext:
        return _AcquireContext(self._connections.pop(0))

    async def expire_connections(self) -> None:
        self.expire_calls += 1


@pytest.mark.asyncio
async def test_search_knowledge_retries_on_connection_drop() -> None:
    pool = FakePool()
    repository = UniversityRepository(pool)  # type: ignore[arg-type]

    matches = await repository.search_knowledge(
        "Какие документы нужны иностранцам?",
        preferred_sources={"knowledge/bhu_admissions.md"},
    )

    assert len(matches) == 1
    assert matches[0].chunk.source == "knowledge/bhu_admissions.md"
    assert pool.expire_calls == 1
