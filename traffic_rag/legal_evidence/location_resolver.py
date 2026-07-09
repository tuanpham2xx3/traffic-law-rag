"""Resolve legal locations from query text and retrieved chunks."""

from __future__ import annotations

import re
import unicodedata
from typing import Any, Mapping

from .schema import EvidenceIntent, EvidenceWarning, ResolvedLegalLocation


_ARTICLE_RE = re.compile(r"(?:điều|dieu)\s+(\d+)", re.IGNORECASE)
_CLAUSE_RE = re.compile(r"(?:khoản|khoan)\s+(\d+)", re.IGNORECASE)
_POINT_RE = re.compile(r"(?:điểm|diem)\s+([a-zđ]|dd)\b", re.IGNORECASE)


def strip_accents(value: str) -> str:
    normalized = unicodedata.normalize("NFD", value)
    return "".join(char for char in normalized if unicodedata.category(char) != "Mn").replace("đ", "d").replace("Đ", "D")


def classify_intent(query: str) -> EvidenceIntent:
    folded = strip_accents(query).casefold()
    if any(term in folded for term in ("hieu luc", "con hieu luc", "het hieu luc")):
        return "validity_lookup"
    if any(term in folded for term in ("cac hanh vi", "liet ke", "bao gom", "nhung hanh vi")):
        return "enumerate_violations"
    if "diem " in folded:
        return "point_lookup"
    if "dieu " in folded or "khoan " in folded:
        return "legal_location_lookup"
    return "scenario_answer" if query.strip() else "unknown"


def _point(value: str | None) -> str | None:
    if not value:
        return None
    clean = value.casefold()
    return "dd" if clean in {"đ", "dd"} else clean


def _query_location_parts(query: str) -> tuple[str | None, str | None, str | None]:
    article = None
    clause = None
    point = None
    for text in (query, strip_accents(query)):
        article_match = _ARTICLE_RE.search(text)
        clause_match = _CLAUSE_RE.search(text)
        point_match = _POINT_RE.search(text)
        article = article or (article_match.group(1) if article_match else None)
        clause = clause or (clause_match.group(1) if clause_match else None)
        point = point or (_point(point_match.group(1)) if point_match else None)
    return article, clause, point


def _unit_id(doc_id: str, article: str, clause: str | None = None, point: str | None = None) -> str:
    parts = [doc_id, f"dieu_{article}"]
    if clause:
        parts.append(f"khoan_{clause}")
    if point:
        parts.append(f"diem_{point}")
    return "::".join(parts)


def _doc_ids_from_retrieved(retrieved_chunk_ids: list[str], units: Mapping[str, Any]) -> list[str]:
    doc_ids: list[str] = []
    for chunk_id in retrieved_chunk_ids:
        unit = units.get(chunk_id) or {}
        doc_id = unit.get("doc_id")
        if doc_id and doc_id not in doc_ids:
            doc_ids.append(str(doc_id))
    return doc_ids


def resolve_locations(
    *,
    query: str,
    retrieved_chunk_ids: list[str],
    unit_index: Mapping[str, Any],
    location_index: Mapping[str, Any],
    warnings: list[EvidenceWarning],
) -> list[ResolvedLegalLocation]:
    units = unit_index.get("units") or {}
    locations = location_index.get("locations") or {}
    article, clause, point = _query_location_parts(query)
    resolved: list[ResolvedLegalLocation] = []
    if article:
        candidate_docs = _doc_ids_from_retrieved(retrieved_chunk_ids, units)
        if not candidate_docs:
            candidate_docs = sorted({str(unit.get("doc_id")) for unit in units.values() if unit.get("doc_id")})
        for doc_id in candidate_docs:
            legal_unit_id = _unit_id(doc_id, article, clause, point)
            if legal_unit_id in locations:
                resolved.append(
                    ResolvedLegalLocation(
                        legal_unit_id=legal_unit_id,
                        doc_id=doc_id,
                        article=article,
                        clause=clause,
                        point=point,
                        source="query",
                    )
                )
        if not resolved:
            warnings.append(
                EvidenceWarning(
                    code="query_location_not_found",
                    message="No legal index location matched the explicit query location.",
                    detail={"article": article, "clause": clause, "point": point},
                )
            )
    if resolved:
        return resolved

    seen: set[str] = set()
    for chunk_id in retrieved_chunk_ids:
        unit = units.get(chunk_id)
        if not unit:
            continue
        legal_unit_id = str(unit.get("legal_unit_id") or "")
        if not legal_unit_id or legal_unit_id in seen:
            continue
        seen.add(legal_unit_id)
        resolved.append(
            ResolvedLegalLocation(
                legal_unit_id=legal_unit_id,
                doc_id=unit.get("doc_id"),
                article=unit.get("article"),
                clause=unit.get("clause"),
                point=unit.get("point"),
                source="retrieved_chunk",
            )
        )
    return resolved

