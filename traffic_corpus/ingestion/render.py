"""Render normalized extraction documents back to Markdown."""

from __future__ import annotations

from traffic_corpus.ingestion.schema import ExtractedDocument


def document_to_markdown(doc: ExtractedDocument, *, include_page_markers: bool = True) -> str:
    if not doc.blocks and doc.markdown is not None:
        return doc.markdown.strip()
    parts: list[str] = []
    last_page: int | None = None
    for block in doc.blocks:
        text = block.text.strip()
        if not text:
            continue
        if include_page_markers and block.page != last_page:
            parts.append(f"<!-- tc_page: {block.page} method: {block.method} -->")
            last_page = block.page
        parts.append(text)
    if parts:
        return "\n\n".join(parts).strip()
    return (doc.markdown or "").strip()
