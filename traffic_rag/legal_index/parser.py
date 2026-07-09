"""Deterministic parsing for corpus legal unit locations."""

from __future__ import annotations

import re
from typing import Any, Mapping

from .schema import LegalIndexWarning, LegalLocation, Level


_SEGMENT_RE = re.compile(r"^(dieu|khoan|diem)[_-]([0-9a-zA-Z]+)$", re.IGNORECASE)
_ARTICLE_RE = re.compile(r"(?:điều|dieu)\s+(\d+)", re.IGNORECASE)


def _clean_number(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    match = re.search(r"\d+", text)
    return match.group(0) if match else text.lower()


def _clean_point(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    if text in {"đ", "dd"}:
        return "dd"
    match = re.search(r"(?:đ|dd|[a-z])", text, re.IGNORECASE)
    if not match:
        return text
    value = match.group(0).lower()
    return "dd" if value == "đ" else value


def _level(article: str | None, clause: str | None, point: str | None, source_level: str | None) -> Level:
    if point:
        return "point"
    if clause:
        return "clause"
    if article:
        return "article"
    if source_level == "section_or_paragraph":
        return "section_or_paragraph"
    return "unknown"


def parse_location_from_chunk_id(chunk_id: str, doc_id: str | None = None, source_level: str | None = None) -> LegalLocation | None:
    parts = chunk_id.split("::")
    if len(parts) < 2:
        return None
    parsed_doc_id = parts[0]
    article: str | None = None
    clause: str | None = None
    point: str | None = None
    for part in parts[1:]:
        if part.isdigit():
            continue
        match = _SEGMENT_RE.match(part)
        if not match:
            continue
        kind, raw_value = match.groups()
        if kind.lower() == "dieu":
            article = _clean_number(raw_value)
        elif kind.lower() == "khoan":
            clause = _clean_number(raw_value)
        elif kind.lower() == "diem":
            point = _clean_point(raw_value)
    if not article:
        return None
    final_doc_id = doc_id or parsed_doc_id
    return LegalLocation(
        doc_id=final_doc_id,
        article=article,
        clause=clause,
        point=point,
        level=_level(article, clause, point, source_level),
    )


def parse_location_from_article_path(
    row: Mapping[str, Any],
    *,
    warnings: list[LegalIndexWarning],
) -> LegalLocation | None:
    article_path = row.get("article_path")
    if not isinstance(article_path, Mapping):
        return None
    doc_id = str(row.get("doc_id") or "").strip()
    if not doc_id:
        return None
    article = _clean_number(article_path.get("article"))
    clause = _clean_number(article_path.get("clause"))
    point = _clean_point(article_path.get("point"))
    if not article:
        for heading in row.get("heading_chain") or []:
            match = _ARTICLE_RE.search(str(heading))
            if match:
                article = match.group(1)
                break
    if not article:
        return None
    location = LegalLocation(
        doc_id=doc_id,
        article=article,
        clause=clause,
        point=point,
        level=_level(article, clause, point, str(row.get("level") or "")),
    )
    warnings.append(
        LegalIndexWarning(
            code="fallback_article_path",
            chunk_id=str(row.get("chunk_id") or ""),
            legal_unit_id=location.legal_unit_id,
            message="Parsed legal location from article_path/heading_chain fallback.",
        )
    )
    return location


def parse_row_location(row: Mapping[str, Any], warnings: list[LegalIndexWarning]) -> LegalLocation | None:
    chunk_id = str(row.get("chunk_id") or "").strip()
    doc_id = str(row.get("doc_id") or "").strip() or None
    source_level = str(row.get("level") or "")
    location = parse_location_from_chunk_id(chunk_id, doc_id=doc_id, source_level=source_level)
    fallback = parse_location_from_article_path(row, warnings=[]) if not location else None
    if location and isinstance(row.get("article_path"), Mapping):
        article_path_location = parse_location_from_article_path(row, warnings=[])
        if article_path_location and article_path_location.legal_unit_id != location.legal_unit_id:
            warnings.append(
                LegalIndexWarning(
                    code="location_mismatch",
                    chunk_id=chunk_id,
                    legal_unit_id=location.legal_unit_id,
                    message="chunk_id legal location differs from article_path location.",
                    detail={"article_path_legal_unit_id": article_path_location.legal_unit_id},
                )
            )
    if location:
        return location
    if fallback:
        warnings.append(
            LegalIndexWarning(
                code="fallback_article_path",
                chunk_id=chunk_id,
                legal_unit_id=fallback.legal_unit_id,
                message="Parsed legal location from article_path/heading_chain fallback.",
            )
        )
        return fallback
    warnings.append(
        LegalIndexWarning(
            code="unparsed_chunk_id",
            chunk_id=chunk_id or None,
            legal_unit_id=None,
            message="Could not parse legal location from chunk_id or article_path.",
        )
    )
    return None
