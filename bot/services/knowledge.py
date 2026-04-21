from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

from ..text_utils import join_non_empty


@dataclass(frozen=True)
class ParsedKnowledgeChunk:
    heading: str
    body: str
    search_text: str


@dataclass(frozen=True)
class ParsedKnowledgeDocument:
    doc_key: str
    title: str
    source_url: str | None
    checksum: str
    chunks: tuple[ParsedKnowledgeChunk, ...]


class MarkdownKnowledgeBase:
    def __init__(self, project_root: Path, knowledge_dir: Path) -> None:
        self._project_root = project_root
        self._knowledge_dir = knowledge_dir

    def load_documents(self) -> list[ParsedKnowledgeDocument]:
        return [self._parse_document(path) for path in self._collect_markdown_paths()]

    def _collect_markdown_paths(self) -> list[Path]:
        paths: set[Path] = set()
        if self._knowledge_dir.exists():
            paths.update(self._knowledge_dir.rglob("*.md"))
        paths.update(self._project_root.glob("*.md"))
        return sorted(
            path
            for path in paths
            if path.name.lower() != "readme.md" or path.parent != self._knowledge_dir
        )

    def _parse_document(self, path: Path) -> ParsedKnowledgeDocument:
        raw_text = path.read_text(encoding="utf-8")
        lines = raw_text.splitlines()

        fallback_title = path.stem.replace("_", " ").strip()
        title = fallback_title
        source_url: str | None = None
        chunks: list[ParsedKnowledgeChunk] = []
        current_heading = fallback_title
        current_lines: list[str] = []

        for line in lines:
            stripped = line.strip()
            lowered = stripped.casefold()
            if lowered.startswith("источник:") or lowered.startswith("source:"):
                continue
            if lowered.startswith("url:"):
                source_url = stripped.split(":", 1)[1].strip()
                continue
            if stripped.startswith("#"):
                self._flush_chunk(chunks, current_heading, current_lines)
                current_heading = stripped.lstrip("#").strip() or fallback_title
                current_lines = []
                if title == fallback_title:
                    title = current_heading
                continue
            current_lines.append(line)

        self._flush_chunk(chunks, current_heading, current_lines)
        checksum = hashlib.sha256(raw_text.encode("utf-8")).hexdigest()

        return ParsedKnowledgeDocument(
            doc_key=path.relative_to(self._project_root).as_posix(),
            title=title,
            source_url=source_url,
            checksum=checksum,
            chunks=tuple(chunks),
        )

    @staticmethod
    def _flush_chunk(
        chunks: list[ParsedKnowledgeChunk],
        heading: str,
        lines: list[str],
    ) -> None:
        body = "\n".join(lines).strip()
        if not body:
            return
        chunks.append(
            ParsedKnowledgeChunk(
                heading=heading,
                body=body,
                search_text=join_non_empty((heading, body), separator="\n"),
            )
        )
