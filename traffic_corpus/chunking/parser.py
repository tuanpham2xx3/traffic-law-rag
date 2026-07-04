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
    """Group Markdown body into logical blocks while keeping tables intact."""
    lines = body.splitlines()
    blocks: list[str] = []
    current: list[str] = []
    table_group: list[str] = []
    in_table = False

    def flush_current() -> None:
        nonlocal current
        if current:
            blocks.append("\n".join(current).strip())
            current = []

    def flush_table() -> None:
        nonlocal table_group, in_table
        if table_group:
            blocks.append("\n".join(table_group).strip())
            table_group = []
        in_table = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("#"):
            flush_table()
            flush_current()
            blocks.append(line.rstrip())
            continue
        if re.match(r"^\d+[\.\)]\s+", stripped) or re.match(r"^[a-zđ]\)\s+", stripped, re.I):
            flush_table()
            flush_current()
            current = [line.rstrip()]
            continue
        if re.match(
            r"^[\"“”']?\s*(?:Đii?ều|Điều|Dieu|Diéu|DIEU)\s+\d+[\.,]\s+",
            stripped,
            re.I,
        ) or re.match(r"^(?:Chuong|Phan)\s+\S+", stripped, re.I):
            flush_table()
            flush_current()
            blocks.append(line.rstrip())
            continue
        starts_table_context = stripped.startswith("**") and any(
            marker in stripped for marker in ("Bảng", "Phụ lục", "Biểu", "Hình")
        )
        is_table_line = stripped.startswith("|")
        is_fact_line = stripped.startswith(">")
        if starts_table_context or is_table_line or (in_table and is_fact_line):
            flush_current()
            table_group.append(line.rstrip())
            in_table = True
            continue
        if in_table and not stripped:
            table_group.append("")
            continue
        if in_table:
            flush_table()
        if not stripped:
            flush_current()
            continue
        current.append(line.rstrip())
    flush_table()
    flush_current()
    return [b for b in blocks if b.strip()]
