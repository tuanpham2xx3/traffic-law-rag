"""Deterministic RF11 citation audit against an evidence pack."""

from __future__ import annotations

import re
from typing import Any, Iterable, Mapping

from .location_resolver import strip_accents
from .schema import CitationAuditResult


_LEGAL_MENTION_RE = re.compile(
    r"(?:(?:điểm|diem)\s+(?P<point>[a-zđ]|dd)\s+)?"
    r"(?:(?:khoản|khoan)\s+(?P<clause>\d+)\s+)?"
    r"(?:điều|dieu)\s+(?P<article>\d+)",
    re.IGNORECASE,
)


def _is_legal_unit_id(value: str) -> bool:
    return "::dieu_" in value and not re.search(r"::\d{3,}$", value)


def _unit_for_chunk(chunk_id: str, pack: Mapping[str, Any]) -> str | None:
    for row in pack.get("pack_context") or []:
        if str(row.get("chunk_id")) != chunk_id:
            continue
        legal_path = row.get("legal_path") if isinstance(row.get("legal_path"), Mapping) else {}
        doc_id = str(row.get("doc_id") or "")
        article = str(legal_path.get("article") or "").replace("Điều", "").replace("Dieu", "").strip()
        clause = str(legal_path.get("clause") or "").strip()
        point = str(legal_path.get("point") or "").strip().casefold()
        if not doc_id or not article:
            return None
        parts = [doc_id, f"dieu_{article}"]
        if clause and clause != "None":
            parts.append(f"khoan_{clause}")
        if point and point != "None":
            parts.append(f"diem_{'dd' if point == 'đ' else point}")
        return "::".join(parts)
    return None


def _mentioned_units(answer: str, pack: Mapping[str, Any]) -> list[str]:
    docs = sorted({str(row.get("doc_id")) for row in pack.get("pack_context") or [] if row.get("doc_id")})
    if not docs:
        return []
    mentions: list[str] = []
    for text in (answer, strip_accents(answer)):
        for match in _LEGAL_MENTION_RE.finditer(text):
            article = match.group("article")
            clause = match.group("clause")
            point = match.group("point")
            if point:
                point = "dd" if point.casefold() in {"đ", "dd"} else point.casefold()
            for doc_id in docs:
                parts = [doc_id, f"dieu_{article}"]
                if clause:
                    parts.append(f"khoan_{clause}")
                if point:
                    parts.append(f"diem_{point}")
                unit_id = "::".join(parts)
                if unit_id not in mentions:
                    mentions.append(unit_id)
    return mentions


def _has_validity_evidence(citation: str, pack: Mapping[str, Any]) -> bool:
    for row in pack.get("pack_context") or []:
        if str(row.get("chunk_id")) != citation:
            continue
        validity = row.get("validity")
        return bool(row.get("effective_date") or (isinstance(validity, Mapping) and validity.get("effective_date")))
    return False


def _repair_action(result: CitationAuditResult) -> str:
    if result.invented_citations or result.legal_unit_id_citations or result.out_of_pack_mentions:
        return "regenerate_with_pack"
    if result.missing_required_units:
        return "expand_pack"
    if result.uncited_claims or result.validity_issues:
        return "regenerate_with_pack"
    return "none"


def audit_citations(
    *,
    answer: str,
    citations: Iterable[str],
    evidence_pack: Mapping[str, Any],
) -> CitationAuditResult:
    citations = list(dict.fromkeys(map(str, citations)))
    allowed = set(map(str, evidence_pack.get("allowed_chunk_ids") or []))
    expanded_units = set(map(str, evidence_pack.get("expanded_legal_units") or []))
    required_units = set(map(str, evidence_pack.get("required_legal_units") or []))
    invented = [citation for citation in citations if citation not in allowed]
    legal_unit_citations = [citation for citation in citations if _is_legal_unit_id(citation)]
    cited_units = {unit for citation in citations if (unit := _unit_for_chunk(citation, evidence_pack))}
    missing_required = sorted(required_units - cited_units) if required_units else []
    mentions = _mentioned_units(answer, evidence_pack)
    out_of_pack = sorted(unit for unit in mentions if unit not in expanded_units)
    uncited_claims = []
    if mentions and not citations:
        uncited_claims.append("answer mentions legal locations but has no citations")
    folded = strip_accents(answer).casefold()
    validity_issues = []
    if any(term in folded for term in ("hieu luc", "het hieu luc", "con hieu luc")):
        if not any(_has_validity_evidence(citation, evidence_pack) for citation in citations):
            validity_issues.append("validity claim has no citation with effective-date evidence")
    result = CitationAuditResult(
        passed=not (invented or legal_unit_citations or uncited_claims or missing_required or out_of_pack or validity_issues),
        invented_citations=invented,
        legal_unit_id_citations=legal_unit_citations,
        uncited_claims=uncited_claims,
        missing_required_units=missing_required,
        out_of_pack_mentions=out_of_pack,
        validity_issues=validity_issues,
    )
    result.repair_action = _repair_action(result) if not result.passed else "none"
    return result
