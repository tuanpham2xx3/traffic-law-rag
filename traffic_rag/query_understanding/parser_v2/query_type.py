"""Legal citation and validity classification without destructive early returns."""

from __future__ import annotations

import re

from .normalize import NormalizedText
from .schema import LegalLocationV2, QueryType


_DOC_RE = re.compile(r"\b(?:(?:nghi dinh|thong tu|luat)\s+(?:so\s+)?)?(\d{1,4}\s*/\s*\d{4})(?:\s*/[a-z0-9-]+)?", re.I)
_ARTICLE_RE = re.compile(r"\bdieu\s+(\d+[a-z]?)\b", re.I)
_CLAUSE_RE = re.compile(r"\bkhoan\s+(\d+)\b", re.I)
_POINT_RE = re.compile(r"\bdiem\s+([a-z]|dd)\b", re.I)
_VALIDITY_RE = re.compile(r"\b(?:con|het|mat)\s+hieu\s+luc\b|\bhieu\s+luc\s+(?:tu|den)\b|\bbi\s+bai\s+bo\b|\bduoc\s+thay\s+the\b|\b(?:truoc|sau)\s+(?:nam\s+)?20\d{2}\b")


def extract_legal_location(normalized: NormalizedText) -> LegalLocationV2 | None:
    spans = []
    document = _DOC_RE.search(normalized.text)
    article = _ARTICLE_RE.search(normalized.text)
    clause = _CLAUSE_RE.search(normalized.text)
    point = _POINT_RE.search(normalized.text)
    for match in (document, article, clause, point):
        if match:
            spans.append(normalized.original_span(match.start(), match.end()))
    if not spans:
        return None
    return LegalLocationV2(
        document_number=re.sub(r"\s+", "", document.group(1)) if document else None,
        article=article.group(1) if article else None,
        clause=clause.group(1) if clause else None,
        point=point.group(1) if point else None,
        spans=tuple(spans),
    )


def has_validity_intent(normalized: NormalizedText) -> bool:
    return _VALIDITY_RE.search(normalized.text) is not None


def classify_query_type(*, has_citation: bool, has_validity: bool, has_scenario: bool) -> QueryType:
    if has_scenario and (has_citation or has_validity):
        return QueryType.MIXED
    if has_validity:
        return QueryType.VALIDITY
    if has_citation:
        return QueryType.EXACT_CITATION
    if has_scenario:
        return QueryType.NATURAL
    return QueryType.NON_LEGAL
