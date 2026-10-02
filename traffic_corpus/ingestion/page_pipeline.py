"""Page-level native/Paddle/Tesseract extraction orchestration."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from traffic_corpus.ingestion.extract import extract_with_pdfplumber
from traffic_corpus.ingestion.ocr import ocr_image_to_text
from traffic_corpus.ingestion.paddle_ocr import (
    PaddleConfig,
    PaddleOcrUnavailable,
    PaddlePageOcr,
    PaddleStructureOcr,
    render_pdf_page,
)
from traffic_corpus.ingestion.page_classifier import PageRoute, inspect_pdf_pages
from traffic_corpus.ingestion.quality import evaluate_text_layer_quality
from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument
from traffic_corpus.ingestion.vietnamese_ocr_checker import find_ocr_issues


def page_text_quality_penalty(text: str) -> int:
    """Lower is better; penalize short, corrupt and implausibly unaccented OCR."""

    value = (text or "").strip()
    letters = [char for char in value if char.isalpha()]
    accented = sum(
        unicodedata.normalize("NFD", char) != char or char in "đĐ" for char in letters
    )
    accent_ratio = accented / len(letters) if letters else 0.0
    bad_markers = sum(value.count(marker) for marker in ("\ufffd", "\x00", "(cid:)", "\u25a1", "\u25a0"))
    issues = find_ocr_issues(value, source_file="", doc_id="")
    short_penalty = max(0, 800 - len(value))
    accent_penalty = int(max(0.0, 0.12 - accent_ratio) * 10_000) if len(letters) >= 300 else 0
    heading_penalty = 250 if len(value) >= 1200 and not re.search(r"\b(?:Điều|Diu|Dieu)\s+\d+", value, re.I) else 0
    return short_penalty + accent_penalty + (bad_markers * 30) + (len(issues) * 20) + heading_penalty


def extract_document_pagewise(
    pdf_path: str | Path,
    *,
    paddle_config: PaddleConfig | None = None,
    max_pages: int | None = None,
    tesseract_timeout_seconds: int = 30,
    paddle_duel_pages: int = 2,
) -> tuple[ExtractedDocument, list[PageRoute]]:
    """Preserve good native pages and OCR only pages that need it."""

    path = Path(pdf_path)
    cfg = paddle_config or PaddleConfig()
    routes = inspect_pdf_pages(path, max_pages=max_pages)
    native = extract_with_pdfplumber(path)
    native_by_page = {block.page: block.text for block in native.blocks}
    paddle: PaddlePageOcr | None = None
    structure: PaddleStructureOcr | None = None
    paddle_disabled = False
    duel_attempts = 0
    duel_wins: dict[str, int] = {"paddle": 0, "tesseract": 0}
    warnings: list[str] = []
    blocks: list[ExtractBlock] = []

    for route in routes:
        if route.backend == "pdfplumber":
            blocks.append(
                ExtractBlock(
                    text=native_by_page.get(route.page, ""),
                    page=route.page,
                    method="pdfplumber",
                    block_type="page",
                    raw={"route": route.to_dict()},
                )
            )
            continue

        image = render_pdf_page(path, route.page - 1, dpi=cfg.dpi)
        text = ""
        selected_method = "paddleocr"
        paddle_locked_out = (
            paddle_duel_pages > 0
            and duel_attempts >= paddle_duel_pages
            and duel_wins["tesseract"] == duel_attempts
        )
        if paddle_locked_out:
            warnings.append(f"page_{route.page}:adaptive_tesseract_lock")
        if route.backend == "ppstructure" and not paddle_disabled and not paddle_locked_out:
            try:
                structure = structure or PaddleStructureOcr(cfg)
                text = structure.recognize_image(image)
                selected_method = "ppstructure"
            except PaddleOcrUnavailable as exc:
                warnings.append(f"page_{route.page}:ppstructure_unavailable:{type(exc).__name__}")
            except Exception as exc:  # pragma: no cover - model/runtime dependent
                warnings.append(f"page_{route.page}:ppstructure_error:{type(exc).__name__}")

        if not text and not paddle_disabled and not paddle_locked_out:
            try:
                paddle = paddle or PaddlePageOcr(cfg)
                text = "\n".join(value for value, _ in paddle.recognize_image(image)).strip()
                selected_method = "paddleocr"
            except PaddleOcrUnavailable as exc:
                paddle_disabled = True
                warnings.append(f"paddle_unavailable:{type(exc).__name__}")
            except Exception as exc:  # pragma: no cover - model/runtime dependent
                warnings.append(f"page_{route.page}:paddle_error:{type(exc).__name__}")

        # Tesseract is deliberately kept as a candidate even when Paddle works.
        # Vietnamese scans in this corpus sometimes lose many diacritics with the
        # Latin PP-OCRv5 recognizer, so selecting on a measured per-page score is
        # safer than hard-coding a preferred engine.
        tesseract = ocr_image_to_text(image, timeout_seconds=tesseract_timeout_seconds)
        warnings.extend(f"page_{route.page}:{item}" for item in tesseract.warnings)
        candidate_scores: dict[str, int] = {}
        if text:
            candidate_scores[selected_method] = page_text_quality_penalty(text)
        if tesseract.text:
            candidate_scores["tesseract"] = page_text_quality_penalty(tesseract.text)
        if tesseract.text and (
            not text or candidate_scores["tesseract"] < candidate_scores[selected_method]
        ):
            text = tesseract.text
            selected_method = "tesseract"
            warnings.append(f"page_{route.page}:quality_selected_tesseract")
        elif text:
            warnings.append(f"page_{route.page}:quality_selected_{selected_method}")
        else:
            warnings.append(f"page_{route.page}:all_ocr_candidates_empty")

        if not paddle_locked_out and "tesseract" in candidate_scores and any(
            name in candidate_scores for name in ("paddleocr", "ppstructure")
        ):
            duel_attempts += 1
            if selected_method == "tesseract":
                duel_wins["tesseract"] += 1
            else:
                duel_wins["paddle"] += 1

        blocks.append(
            ExtractBlock(
                text=text,
                page=route.page,
                method=selected_method,  # type: ignore[arg-type]
                block_type="page",
                raw={"route": route.to_dict(), "candidate_scores": candidate_scores},
            )
        )

    doc = ExtractedDocument(
        source_file=str(path),
        method="page_auto",
        blocks=blocks,
        warnings=warnings,
    )
    doc.quality = evaluate_text_layer_quality(doc)
    doc.quality["page_count"] = len(routes)
    doc.quality["route_counts"] = _route_counts(routes)
    doc.quality["ocr_duel"] = {"attempts": duel_attempts, "wins": duel_wins}
    return doc, routes


def _route_counts(routes: list[PageRoute]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for route in routes:
        counts[route.kind] = counts.get(route.kind, 0) + 1
    return dict(sorted(counts.items()))
