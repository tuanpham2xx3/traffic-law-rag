"""Small deterministic traffic-law ontology for scenario parsing."""

from __future__ import annotations

import re
from dataclasses import dataclass

from traffic_corpus.chunking.bm25 import strip_vietnamese_accents

from traffic_rag.query_understanding.scenario_schema import (
    CONFIDENCE_HIGH,
    CONFIDENCE_LOW,
    OntologyMatch,
)


@dataclass(frozen=True)
class OntologyEntry:
    surfaces: tuple[str, ...]
    canonical: str | None
    legal_terms: tuple[str, ...]
    confidence: str = CONFIDENCE_HIGH
    ambiguous: bool = False


ONTOLOGY: tuple[OntologyEntry, ...] = (
    OntologyEntry(("xe máy", "xe may"), "xe mô tô", ("xe mô tô", "xe gắn máy")),
    OntologyEntry(("mô tô", "mo to", "moto"), "xe mô tô", ("xe mô tô",)),
    OntologyEntry(("gắn máy", "gan may"), "xe gắn máy", ("xe gắn máy",)),
    OntologyEntry(("ô tô", "o to", "oto", "xe con"), "xe ô tô", ("xe ô tô",)),
    OntologyEntry(("xi nhan",), "tín hiệu báo rẽ", ("tín hiệu báo rẽ", "báo hiệu hướng rẽ")),
    OntologyEntry(("bật đèn rẽ", "bat den re"), "tín hiệu báo rẽ", ("tín hiệu báo rẽ", "báo hiệu hướng rẽ")),
    OntologyEntry(("vượt đèn đỏ", "vuot den do"), "không chấp hành hiệu lệnh đèn tín hiệu giao thông", ("đèn tín hiệu giao thông",)),
    OntologyEntry(("đi ngược chiều", "di nguoc chieu"), None, ("đi ngược chiều của đường một chiều", "đi ngược chiều trên đường có biển cấm"), CONFIDENCE_LOW, True),
    OntologyEntry(("say rượu", "say ruou"), "có nồng độ cồn", ("nồng độ cồn",)),
    OntologyEntry(("thổi nồng độ cồn", "thoi nong do con"), "kiểm tra nồng độ cồn", ("kiểm tra nồng độ cồn",)),
    OntologyEntry(("bằng lái", "bang lai", "gplx"), "giấy phép lái xe", ("giấy phép lái xe",)),
    OntologyEntry(("mất bằng", "mat bang"), None, ("không có giấy phép lái xe", "không mang theo giấy phép lái xe"), CONFIDENCE_LOW, True),
    OntologyEntry(("đăng kiểm", "dang kiem"), "kiểm định", ("kiểm định",)),
    OntologyEntry(("quá tốc độ", "qua toc do"), "điều khiển xe chạy quá tốc độ quy định", ("chạy quá tốc độ quy định",)),
    OntologyEntry(("chở 3", "cho 3"), "chở quá số người quy định", ("chở quá số người quy định",)),
    OntologyEntry(("không mũ", "khong mu"), "không đội mũ bảo hiểm", ("không đội mũ bảo hiểm",)),
    OntologyEntry(("camera khoang khách", "camera khoang khach"), "thiết bị ghi nhận hình ảnh người lái xe", ("thiết bị ghi nhận hình ảnh người lái xe", "camera")),
)


def _contains_surface(query_folded: str, surface: str) -> bool:
    # Vehicle aliases such as ``o to`` must be matched as complete terms.
    # Plain substring matching made ``mo to`` (motorcycle) also match ``o to``
    # (car), contaminating retrieval queries with the wrong vehicle family.
    folded_surface = strip_vietnamese_accents(surface).strip()
    if not folded_surface:
        return False
    return re.search(rf"(?<![a-z0-9]){re.escape(folded_surface)}(?![a-z0-9])", query_folded) is not None


def lookup_ontology(query: str) -> tuple[OntologyMatch, ...]:
    folded = strip_vietnamese_accents(query)
    matches: list[OntologyMatch] = []
    seen: set[tuple[str, str | None]] = set()
    for entry in ONTOLOGY:
        for surface in entry.surfaces:
            if not _contains_surface(folded, surface):
                continue
            key = (surface, entry.canonical)
            if key in seen:
                continue
            seen.add(key)
            matches.append(
                OntologyMatch(
                    surface=surface,
                    canonical=entry.canonical,
                    legal_terms=entry.legal_terms,
                    confidence=entry.confidence,
                    ambiguous=entry.ambiguous,
                )
            )
            break
    return tuple(matches)


def legal_terms_for_query(query: str) -> tuple[str, ...]:
    terms: list[str] = []
    for match in lookup_ontology(query):
        if match.canonical:
            terms.append(match.canonical)
        terms.extend(match.legal_terms)
    return tuple(dict.fromkeys(term for term in terms if term))


def vehicle_types_for_query(query: str) -> tuple[str, ...]:
    terms: list[str] = []
    for match in lookup_ontology(query):
        legal_terms = set(match.legal_terms)
        if {"xe mô tô", "xe gắn máy"} & legal_terms:
            terms.extend([term for term in match.legal_terms if term in {"xe mô tô", "xe gắn máy"}])
        elif "xe ô tô" in legal_terms:
            terms.append("xe ô tô")
    return tuple(dict.fromkeys(terms))
