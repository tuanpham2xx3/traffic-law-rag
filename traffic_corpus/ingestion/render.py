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
        if include_page_markers and block.page != last_page:
            parts.append(f"<!-- tc_page: {block.page} method: {block.method} -->")
            last_page = block.page
        if text:
            parts.append(text)
        elif include_page_markers:
            # Keep provenance for a scanned/blank page instead of silently
            # dropping its page marker.  The HTML comment is ignored by
            # chunking but lets QA prove that every PDF page was considered.
            parts.append("<!-- tc_page_empty -->")
    if parts:
        return "\n\n".join(parts).strip()
    return (doc.markdown or "").strip()
