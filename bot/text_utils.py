from __future__ import annotations

from collections.abc import Iterable


RUSSIAN_SUFFIXES = (
    "иями",
    "ями",
    "ами",
    "ого",
    "его",
    "ому",
    "ему",
    "иях",
    "ах",
    "ях",
    "ов",
    "ев",
    "ия",
    "ий",
    "ый",
    "ая",
    "яя",
    "ой",
    "ей",
    "ам",
    "ям",
    "ом",
    "ем",
    "ые",
    "ие",
    "ы",
    "и",
    "а",
    "я",
    "е",
    "у",
    "ю",
)


def normalize_token(token: str) -> str:
    lowered = token.lower()
    for suffix in RUSSIAN_SUFFIXES:
        if lowered.endswith(suffix) and len(lowered) > len(suffix) + 2:
            return lowered[: -len(suffix)]
    return lowered


def tokenize_text(text: str) -> set[str]:
    normalized = [
        character.lower() if character.isalnum() else " "
        for character in text
    ]
    return {
        normalize_token(token)
        for token in "".join(normalized).split()
        if len(token) > 2
    }


def overlap_score(query_terms: set[str], *texts: str) -> int:
    haystack_terms: set[str] = set()
    for text in texts:
        haystack_terms.update(tokenize_text(text))
    return len(query_terms & haystack_terms)


def join_non_empty(parts: Iterable[str | None], separator: str = "\n") -> str:
    return separator.join(part for part in parts if part)
