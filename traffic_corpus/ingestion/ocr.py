from __future__ import annotations

import os
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument

_REPO_ROOT = Path(__file__).resolve().parents[2]
# Directory that directly contains *.traineddata (Tesseract's TESSDATA_PREFIX).
_LOCAL_TESSDATA = _REPO_ROOT / "data" / "tesseract-tessdata" / "tessdata"


def _use_repo_tessdata_if_ready() -> bool:
    """Point Tesseract at repo tessdata when vie+eng are present.

    ``TESSDATA_PREFIX`` must be the folder containing ``*.traineddata`` files
    (not its parent), otherwise ``--list-langs`` / pytesseract break.
    """
    if (_LOCAL_TESSDATA / "vie.traineddata").is_file() and (_LOCAL_TESSDATA / "eng.traineddata").is_file():
        os.environ["TESSDATA_PREFIX"] = str(_LOCAL_TESSDATA)
        return True
    return False


@dataclass
class OcrResult:
    text: str
    warnings: list[str]


def ocr_image_to_text(image: object, *, timeout_seconds: int = 30) -> OcrResult:
    """OCR an already-rendered image with the configured Tesseract languages."""

    warnings: list[str] = []
    lang, lang_warnings = _pick_tesseract_lang()
    warnings.extend(lang_warnings)
    try:
        import pytesseract

        text = pytesseract.image_to_string(image, lang=lang, timeout=timeout_seconds)
    except Exception as exc:  # pragma: no cover - environment dependent
        return OcrResult("", warnings + [f"ocr_image_error:{type(exc).__name__}"])
    return OcrResult((text or "").strip(), warnings)


def _pick_tesseract_lang() -> tuple[str, list[str]]:
    """Pick the best available tesseract language pack.

    We prefer Vietnamese (vie) when installed, but default to English (eng).
    """
    warnings: list[str] = []
    _use_repo_tessdata_if_ready()
    try:
        import pytesseract

        langs = set((pytesseract.get_languages(config="") or []))
    except Exception as e:  # pragma: no cover - environment dependent
        return "eng", [f"ocr_lang_list_error:{type(e).__name__}"]

    if "vie" in langs:
        return "vie", warnings
    if "eng" in langs:
        warnings.append("ocr_lang_fallback:eng_only")
        return "eng", warnings
    if langs:
        chosen = sorted(langs)[0]
        warnings.append(f"ocr_lang_fallback:{chosen}")
        return chosen, warnings
    warnings.append("ocr_lang_fallback:unknown")
    return "eng", warnings


def ocr_pdf_to_text(
    pdf_path: str,
    *,
    dpi: int = 300,
    timeout_seconds: int = 30,
    max_pages: int | None = None,
) -> OcrResult:
    """OCR a PDF that has no text layer (scanned images).

    Uses PyMuPDF to render each page to a bitmap and Tesseract to OCR it.
    """
    warnings: list[str] = []
    lang, lang_warnings = _pick_tesseract_lang()
    warnings.extend(lang_warnings)

    try:
        import fitz  # PyMuPDF
    except Exception as e:  # pragma: no cover - dependency missing
        return OcrResult("", warnings + [f"ocr_missing_pymupdf:{type(e).__name__}"])

    try:
        import pytesseract
    except Exception as e:  # pragma: no cover - dependency missing
        return OcrResult("", warnings + [f"ocr_missing_pytesseract:{type(e).__name__}"])

    try:
        from PIL import Image
    except Exception as e:  # pragma: no cover - dependency missing
        return OcrResult("", warnings + [f"ocr_missing_pillow:{type(e).__name__}"])

    path = Path(pdf_path)
    if not path.is_file():
        return OcrResult("", warnings + ["ocr_pdf_not_found"])

    out_parts: list[str] = []
    try:
        doc = fitz.open(str(path))
    except Exception as e:
        return OcrResult("", warnings + [f"ocr_open_error:{type(e).__name__}"])

    try:
        page_count = doc.page_count if max_pages is None else min(doc.page_count, max_pages)
        if max_pages is not None and doc.page_count > max_pages:
            warnings.append(f"ocr_page_limit_reached:{max_pages}/{doc.page_count}")
        for i in range(page_count):
            page = doc.load_page(i)
            # Scale such that the effective DPI roughly matches the requested target.
            # PyMuPDF default resolution is 72 DPI.
            scale = dpi / 72.0
            mat = fitz.Matrix(scale, scale)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_bytes = pix.tobytes("png")
            try:
                img = Image.open(BytesIO(img_bytes))
                text = pytesseract.image_to_string(img, lang=lang, timeout=timeout_seconds)
            except Exception as e:
                warnings.append(f"page_{i+1}:ocr_error:{type(e).__name__}")
                text = ""
            text = (text or "").strip()
            if text:
                out_parts.append(text)
    finally:
        doc.close()

    # Keep a lossless page boundary. Splitting OCR output on blank lines later
    # treats every paragraph as a PDF page (e.g. 40-page PDFs became 600 pages).
    merged = "\f".join(out_parts).strip()
    if not merged:
        warnings.append("ocr_empty")
    return OcrResult(merged, warnings)


def extract_with_tesseract(
    pdf_path: str,
    *,
    dpi: int = 300,
    timeout_seconds: int = 30,
    max_pages: int | None = None,
) -> ExtractedDocument:
    """Return OCR output using the normalized extraction schema."""
    result = ocr_pdf_to_text(pdf_path, dpi=dpi, timeout_seconds=timeout_seconds, max_pages=max_pages)
    blocks: list[ExtractBlock] = []
    if result.text.strip():
        for index, page_text in enumerate(result.text.split("\f"), start=1):
            if page_text.strip():
                blocks.append(
                    ExtractBlock(
                        text=page_text.strip(),
                        page=index,
                        method="tesseract",
                        block_type="text",
                    )
                )
    return ExtractedDocument(
        source_file=str(pdf_path),
        method="tesseract",
        blocks=blocks,
        markdown=result.text,
        warnings=list(result.warnings),
    )

