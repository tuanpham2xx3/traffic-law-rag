"""Shared extraction schema for OCR/layout backends."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


ExtractMethod = Literal[
    "pdfplumber",
    "mineru",
    "tesseract",
    "paddleocr",
    "ppstructure",
    "page_auto",
]


@dataclass
class ExtractBlock:
    text: str
    page: int
    method: ExtractMethod
    block_type: str = "text"
    bbox: list[float] | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExtractedDocument:
    source_file: str
    method: ExtractMethod
    blocks: list[ExtractBlock]
    markdown: str | None = None
    raw_path: str | None = None
    warnings: list[str] = field(default_factory=list)
    quality: dict[str, Any] = field(default_factory=dict)
