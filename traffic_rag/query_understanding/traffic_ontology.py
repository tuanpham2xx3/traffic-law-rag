"""Small deterministic traffic-law ontology for scenario parsing."""

from __future__ import annotations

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
    OntologyEntry(("kẹp ba", "kep ba", "kẹp bốn", "kep bon"), "chở quá số người quy định", ("chở quá số người quy định",)),
    OntologyEntry(("không mũ", "khong mu"), "không đội mũ bảo hiểm", ("không đội mũ bảo hiểm",)),
    OntologyEntry(("camera khoang khách", "camera khoang khach"), "thiết bị ghi nhận hình ảnh người lái xe", ("thiết bị ghi nhận hình ảnh người lái xe", "camera")),
    OntologyEntry(("bốc đầu", "boc dau", "chạy một bánh", "chay mot banh", "đi một bánh", "di mot banh"), "điều khiển xe chạy bằng một bánh", ("điều khiển xe chạy bằng một bánh", "chạy bằng một bánh")),
    OntologyEntry(("lạng lách", "lang lach", "đánh võng", "danh vong"), "điều khiển xe lạng lách, đánh võng", ("lạng lách", "đánh võng")),
)


def _contains_surface(query_folded: str, surface: str) -> bool:
    return strip_vietnamese_accents(surface) in query_folded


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
    # Keep the public parser contract canonical even when older ontology rows
    # contain legacy UTF-8 mojibake labels.  This fast path also covers common
    # colloquial forms such as "bốc đầu xe máy" before ontology lookup.
    folded = strip_vietnamese_accents(query)
    if any(term in folded for term in ("xe may", "mo to", "moto", "boc dau", "mot banh", "lang lach", "danh vong")):
        return ("motorcycle",)
    if any(term in folded for term in ("o to", "oto", "xe hoi", "xe con")):
        return ("car",)
    if "xe dap" in folded:
        return ("bicycle",)
    if "xe chuyen dung" in folded:
        return ("specialized",)
    terms: list[str] = []
    for match in lookup_ontology(query):
        legal_terms = set(match.legal_terms)
        if {"xe mô tô", "xe gắn máy"} & legal_terms:
            terms.extend([term for term in match.legal_terms if term in {"xe mô tô", "xe gắn máy"}])
        elif "xe ô tô" in legal_terms:
            terms.append("xe ô tô")
    return tuple(dict.fromkeys(terms))
