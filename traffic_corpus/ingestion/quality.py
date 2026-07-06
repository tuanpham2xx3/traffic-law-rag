"""Quality gates for deciding whether a PDF text layer is trustworthy."""

from __future__ import annotations

import re
from statistics import median

from traffic_corpus.ingestion.schema import ExtractedDocument


BAD_MARKERS = ("\ufffd", "(cid:)", "\x00", "\u25a1", "\u25a0")
MOJIBAKE_MARKERS = ("\u00c3", "\u00c2", "\u00c4", "\u00e2\u20ac")

RE_ARTICLE = re.compile(r"(?:\u0110i\u1ec1u|\u0110iu|\u00d0iu|Diu|Dieu|DIEU)\s+\d+[\.,]", re.I)
RE_CLAUSE = re.compile(r"^\s*\d+[\.\)]\s+", re.M)
RE_POINT = re.compile(r"^\s*[a-z\u0111]\)\s+", re.I | re.M)


def evaluate_text_layer_quality(doc: ExtractedDocument) -> dict[str, object]:
    """Return document-level text quality metrics used by the OCR router."""
    by_page: dict[int, int] = {}
    for block in doc.blocks:
        by_page[block.page] = by_page.get(block.page, 0) + len(block.text or "")

    page_count = max(by_page) if by_page else 0
    page_lengths = [by_page.get(i, 0) for i in range(1, page_count + 1)]
    text = "\n".join(block.text or "" for block in doc.blocks)
    chars_total = len(text)
    bad_char_count = sum(text.count(marker) for marker in BAD_MARKERS)
    mojibake_count = sum(text.count(marker) for marker in MOJIBAKE_MARKERS)
    bad_char_ratio = (bad_char_count + mojibake_count) / chars_total if chars_total else 1.0
    empty_page_ratio = (
        sum(1 for count in page_lengths if count <= 0) / page_count if page_count else 1.0
    )
    article_heading_count = len(RE_ARTICLE.findall(text))
    clause_marker_count = len(RE_CLAUSE.findall(text))
    point_marker_count = len(RE_POINT.findall(text))

    return {
        "page_count": page_count,
        "chars_total": chars_total,
        "chars_per_page_median": median(page_lengths) if page_lengths else 0,
        "empty_page_ratio": empty_page_ratio,
        "bad_char_count": bad_char_count,
        "mojibake_count": mojibake_count,
        "bad_char_ratio": bad_char_ratio,
        "article_heading_count": article_heading_count,
        "clause_marker_count": clause_marker_count,
        "point_marker_count": point_marker_count,
    }


def text_layer_route_reasons(metrics: dict[str, object]) -> list[str]:
    """Return route reasons when pdfplumber should not be trusted."""
    page_count = int(metrics.get("page_count") or 0)
    chars_total = int(metrics.get("chars_total") or 0)
    chars_per_page_median = float(metrics.get("chars_per_page_median") or 0)
    empty_page_ratio = float(metrics["empty_page_ratio"]) if "empty_page_ratio" in metrics else 1.0
    bad_char_ratio = float(metrics.get("bad_char_ratio") or 0.0)
    article_heading_count = int(metrics.get("article_heading_count") or 0)
    bad_char_count = int(metrics.get("bad_char_count") or 0)
    mojibake_count = int(metrics.get("mojibake_count") or 0)

    reasons: list[str] = []
    if chars_total <= 0:
        reasons.append("empty_text_layer")
    if empty_page_ratio >= 0.30:
        reasons.append("empty_page_ratio_high")
    if page_count >= 3 and chars_per_page_median < 200:
        reasons.append("chars_per_page_low")
    if bad_char_ratio >= 0.01:
        reasons.append("bad_char_ratio_high")
    if bad_char_count > 0 and bad_char_ratio >= 0.01:
        reasons.append("bad_markers_present")
    if mojibake_count > 0 and bad_char_ratio >= 0.01:
        reasons.append("mojibake_markers_present")
    if page_count >= 3 and article_heading_count == 0:
        reasons.append("article_heading_count_zero")
    return reasons


def is_text_layer_good(doc: ExtractedDocument) -> bool:
    metrics = doc.quality or evaluate_text_layer_quality(doc)
    return not text_layer_route_reasons(metrics)
