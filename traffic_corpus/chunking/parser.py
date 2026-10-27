"""Markdown front matter and block parsing for legal documents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any
import re

import yaml


@dataclass
class ParsedMarkdown:
    metadata: dict[str, Any]
    body: str


@dataclass(frozen=True)
class BodyBlock:
    text: str
    page_start: int | None = None
    page_end: int | None = None


RE_PAGE_MARKER = re.compile(
    r"^\s*<!--\s*tc_page:\s*(\d+)(?:\s+method:\s*[\w.-]+)?\s*-->\s*$",
    re.I,
)
RE_BARE_ARTICLE_BLOCK = re.compile(
    r"^[\"'\u201c\u201d]?\s*(?:\u0110i\u1ec1u|\u0110iu|\u00d0iu|Diu|Dieu|DIEU|Di\u00e9u)\s+\d+\.\s+",
    re.I,
)


def parse_markdown_file(path: Path) -> ParsedMarkdown:
    text = path.read_text(encoding="utf-8")
    if not text.startswith("---\n"):
        return ParsedMarkdown(metadata={}, body=text)
    end = text.find("\n---", 4)
    if end == -1:
        return ParsedMarkdown(metadata={}, body=text)
    raw_meta = text[4:end]
    body = text[end + 4 :].lstrip("\r\n")
    metadata = yaml.safe_load(raw_meta) or {}
    return ParsedMarkdown(metadata=metadata, body=body)


def body_blocks(body: str) -> list[str]:
    """Group Markdown body into logical text blocks while stripping page markers."""
    return [block.text for block in body_blocks_with_pages(body)]


def body_blocks_with_pages(body: str) -> list[BodyBlock]:
    """Group Markdown body into logical blocks while keeping tables intact."""
    lines = body.splitlines()
    blocks: list[BodyBlock] = []
    current: list[str] = []
    current_pages: list[int | None] = []
    table_group: list[str] = []
    table_pages: list[int | None] = []
    in_table = False
    current_page: int | None = None

    def make_block(lines: list[str], pages: list[int | None]) -> BodyBlock | None:
        text = "\n".join(lines).strip()
        if not text:
            return None
        known_pages = [page for page in pages if page is not None]
        if not known_pages:
            return BodyBlock(text=text)
        return BodyBlock(text=text, page_start=min(known_pages), page_end=max(known_pages))

    def append_current(line: str) -> None:
        current.append(line.rstrip())
        current_pages.append(current_page)

    def append_table(line: str) -> None:
        table_group.append(line.rstrip())
        table_pages.append(current_page)

    def flush_current() -> None:
        nonlocal current, current_pages
        if current:
            block = make_block(current, current_pages)
            if block is not None:
                blocks.append(block)
            current = []
            current_pages = []

    def flush_table() -> None:
        nonlocal table_group, table_pages, in_table
        if table_group:
            block = make_block(table_group, table_pages)
            if block is not None:
                blocks.append(block)
            table_group = []
            table_pages = []
        in_table = False

    for line in lines:
        stripped = line.strip()
        page_match = RE_PAGE_MARKER.match(stripped)
        if page_match:
            if not in_table and not table_group:
                flush_current()
            current_page = int(page_match.group(1))
            continue
        if stripped.startswith("#"):
            flush_table()
            flush_current()
            block = make_block([line.rstrip()], [current_page])
            if block is not None:
                blocks.append(block)
            continue
        if re.fullmatch(r"(?:Chương|Phần|Chuong|Phan)\s+(?:[IVXLCDM]+|\d+)", stripped, re.I):
            flush_table()
            flush_current()
            block = make_block([line.rstrip()], [current_page])
            if block is not None:
                blocks.append(block)
            continue
        if re.match(r"^\d+[\.\)]\s+", stripped) or re.match(r"^[a-zđ]\)\s+", stripped, re.I):
            flush_table()
            flush_current()
            append_current(line)
            continue
        if re.match(
            r"^[\"“”']?\s*(?:Đii?ều|Điều|Dieu|Diéu|DIEU)\s+\d+\.\s+",
            stripped,
            re.I,
        ) or re.match(r"^(?:Chuong|Phan)\s+\S+", stripped, re.I):
            flush_table()
            flush_current()
            block = make_block([line.rstrip()], [current_page])
            if block is not None:
                blocks.append(block)
            continue
        if RE_BARE_ARTICLE_BLOCK.match(stripped):
            flush_table()
            flush_current()
            block = make_block([line.rstrip()], [current_page])
            if block is not None:
                blocks.append(block)
            continue
        starts_table_context = stripped.startswith("**") and any(
            marker in stripped for marker in ("Bảng", "Phụ lục", "Biểu", "Hình")
        )
        is_table_line = stripped.startswith("|")
        is_fact_line = stripped.startswith(">")
        if starts_table_context or is_table_line or (in_table and is_fact_line):
            flush_current()
            append_table(line)
            in_table = True
            continue
        if in_table and not stripped:
            append_table("")
            continue
        if in_table:
            flush_table()
        if not stripped:
            flush_current()
            continue
        append_current(line)
    flush_table()
    flush_current()
    return blocks
