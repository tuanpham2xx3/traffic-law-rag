"""Deterministic per-page PDF classification for OCR routing."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal


PageKind = Literal[
    "native_good",
    "native_broken",
    "scan_clean",
    "scan_degraded",
    "complex_layout",
]

_BAD_MARKERS = ("\ufffd", "(cid:)", "\x00", "\u25a1", "\u25a0")
_MOJIBAKE = ("Ã", "Â", "Ä", "â€")
_LEGAL_HEADING = re.compile(r"(?:Điều|Ðiều|Diu|Dieu)\s+\d+[\.,]", re.I)


@dataclass(frozen=True)
class PageRoute:
    page: int
    kind: PageKind
    backend: str
    reasons: tuple[str, ...]
    chars: int
    images: int
    drawings: int
    bad_char_ratio: float

    def to_dict(self) -> dict[str, object]:
        row = asdict(self)
        row["reasons"] = list(self.reasons)
        return row


def classify_page(
    *,
    page_number: int,
    text: str,
    image_count: int = 0,
    drawing_count: int = 0,
    block_count: int = 0,
) -> PageRoute:
    """Classify one page without invoking an OCR model.

    The thresholds are intentionally conservative: a usable native text layer is
    preserved, while pages dominated by images or suspicious layout are routed to
    OCR/layout extraction.
    """

    clean = (text or "").strip()
    chars = len(clean)
    bad_count = sum(clean.count(marker) for marker in _BAD_MARKERS + _MOJIBAKE)
    bad_ratio = bad_count / chars if chars else 1.0
    reasons: list[str] = []

    if chars >= 200 and bad_ratio < 0.01:
        # Many drawings/blocks often means a table, multi-column form or annex.
        if drawing_count >= 40 or block_count >= 80:
            reasons.append("layout_complexity_high")
            return PageRoute(
                page_number,
                "complex_layout",
                "ppstructure",
                tuple(reasons),
                chars,
                image_count,
                drawing_count,
                bad_ratio,
            )
        reasons.append("native_text_layer_good")
        if _LEGAL_HEADING.search(clean):
            reasons.append("legal_heading_detected")
        return PageRoute(
            page_number,
            "native_good",
            "pdfplumber",
            tuple(reasons),
            chars,
            image_count,
            drawing_count,
            bad_ratio,
        )

    if chars >= 40:
        reasons.append("native_text_layer_low_quality")
        if bad_ratio >= 0.01:
            reasons.append("bad_character_ratio_high")
        return PageRoute(
            page_number,
            "native_broken",
            "paddleocr",
            tuple(reasons),
            chars,
            image_count,
            drawing_count,
            bad_ratio,
        )

    if image_count > 0:
        reasons.append("image_without_usable_text")
        kind: PageKind = "scan_degraded" if drawing_count >= 20 else "scan_clean"
        return PageRoute(
            page_number,
            kind,
            "paddleocr",
            tuple(reasons),
            chars,
            image_count,
            drawing_count,
            bad_ratio,
        )

    reasons.append("sparse_page_without_image")
    return PageRoute(
        page_number,
        "native_broken",
        "paddleocr",
        tuple(reasons),
        chars,
        image_count,
        drawing_count,
        bad_ratio,
    )


def inspect_pdf_pages(pdf_path: str | Path, *, max_pages: int | None = None) -> list[PageRoute]:
    """Inspect every selected page using PyMuPDF metadata and text layer."""

    import pymupdf as fitz

    routes: list[PageRoute] = []
    with fitz.open(str(pdf_path)) as doc:
        count = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        for index in range(count):
            page = doc.load_page(index)
            text = page.get_text("text") or ""
            try:
                images = len(page.get_images(full=True))
            except Exception:
                images = 0
            try:
                drawings = len(page.get_drawings())
            except Exception:
                drawings = 0
            try:
                blocks = len(page.get_text("blocks") or [])
            except Exception:
                blocks = 0
            routes.append(
                classify_page(
                    page_number=index + 1,
                    text=text,
                    image_count=images,
                    drawing_count=drawings,
                    block_count=blocks,
                )
            )
    return routes
