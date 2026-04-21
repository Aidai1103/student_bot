from __future__ import annotations

from pathlib import Path

from bot.services.knowledge import MarkdownKnowledgeBase


def test_markdown_knowledge_loader_parses_documents(tmp_path: Path) -> None:
    knowledge_dir = tmp_path / "knowledge"
    knowledge_dir.mkdir()
    file_path = knowledge_dir / "test_doc.md"
    file_path.write_text(
        "# Тестовый раздел\n\nURL: https://example.com/page\n\nПервая строка.\nВторая строка.\n",
        encoding="utf-8",
    )

    knowledge_base = MarkdownKnowledgeBase(project_root=tmp_path, knowledge_dir=knowledge_dir)
    documents = knowledge_base.load_documents()

    assert len(documents) == 1
    document = documents[0]
    assert document.doc_key == "knowledge/test_doc.md"
    assert document.source_url == "https://example.com/page"
    assert document.title == "Тестовый раздел"
    assert len(document.chunks) == 1
    assert "Первая строка." in document.chunks[0].body
