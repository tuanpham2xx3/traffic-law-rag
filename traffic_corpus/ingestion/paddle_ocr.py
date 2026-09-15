"""Optional PaddleOCR v3 adapters for Vietnamese PDF pages.

Imports are lazy so the normal ingestion/test environment does not require the
large Paddle runtime. The adapter targets PP-OCRv5 mobile + Latin recognition,
which includes Vietnamese.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from traffic_corpus.ingestion.quality import evaluate_text_layer_quality
from traffic_corpus.ingestion.schema import ExtractBlock, ExtractedDocument


class PaddleOcrUnavailable(RuntimeError):
    pass


@dataclass(frozen=True)
class PaddleConfig:
    device: str = "cpu"
    dpi: int = 250
    recognition_batch_size: int = 2
    use_orientation: bool = True
    use_unwarping: bool = False
    enable_mkldnn: bool = False


def _result_payload(item: Any) -> dict[str, Any]:
    for attr in ("json", "res"):
        value = getattr(item, attr, None)
        if callable(value):
            value = value()
        if isinstance(value, dict):
            return value.get("res", value) if isinstance(value.get("res", value), dict) else value
    if isinstance(item, dict):
        nested = item.get("res", item)
        return nested if isinstance(nested, dict) else item
    return {}


def texts_from_prediction(result: Iterable[Any] | Any) -> list[tuple[str, float | None]]:
    """Normalize PaddleOCR v3 and legacy output into ordered text lines."""

    if result is None:
        return []
    items = list(result) if not isinstance(result, dict) else [result]
    lines: list[tuple[float, float, str, float | None]] = []
    for item in items:
        payload = _result_payload(item)
        texts = payload.get("rec_texts") or payload.get("texts") or []
        scores = payload.get("rec_scores") or payload.get("scores") or []
        polys = payload.get("rec_polys") or payload.get("dt_polys") or payload.get("polys") or []
        if texts:
            for index, value in enumerate(texts):
                text = str(value or "").strip()
                if not text:
                    continue
                score = float(scores[index]) if index < len(scores) and scores[index] is not None else None
                poly = polys[index] if index < len(polys) else None
                x, y = _poly_origin(poly)
                lines.append((y, x, text, score))
            continue

        # PaddleOCR 2.x compatibility: [box, (text, score)].
        legacy_rows = item if isinstance(item, list) else []
        if len(legacy_rows) == 1 and isinstance(legacy_rows[0], list):
            legacy_rows = legacy_rows[0]
        for row in legacy_rows:
            if not isinstance(row, (list, tuple)) or len(row) < 2:
                continue
            value = row[1]
            if not isinstance(value, (list, tuple)) or not value:
                continue
            text = str(value[0] or "").strip()
            if not text:
                continue
            score = float(value[1]) if len(value) > 1 and value[1] is not None else None
            x, y = _poly_origin(row[0])
            lines.append((y, x, text, score))
    lines.sort(key=lambda row: (round(row[0] / 8), row[1], row[0]))
    return [(text, score) for _, _, text, score in lines]


def _poly_origin(poly: Any) -> tuple[float, float]:
    try:
        points = list(poly)
        xs = [float(point[0]) for point in points]
        ys = [float(point[1]) for point in points]
        return min(xs), min(ys)
    except Exception:
        return 0.0, 0.0


class PaddlePageOcr:
    def __init__(self, config: PaddleConfig | None = None) -> None:
        self.config = config or PaddleConfig()
        self._pipeline: Any = None

    def _load(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline
        try:
            from paddleocr import PaddleOCR
        except Exception as exc:  # pragma: no cover - environment dependent
            raise PaddleOcrUnavailable(
                "PaddleOCR is not installed; install the project 'ocr-v2' extra"
            ) from exc
        try:
            self._pipeline = PaddleOCR(
                text_detection_model_name="PP-OCRv5_mobile_det",
                text_recognition_model_name="latin_PP-OCRv5_mobile_rec",
                text_recognition_batch_size=self.config.recognition_batch_size,
                use_doc_orientation_classify=self.config.use_orientation,
                use_doc_unwarping=self.config.use_unwarping,
                use_textline_orientation=self.config.use_orientation,
                device=self.config.device,
                # Paddle 3.3.1 on Windows can raise
                # ConvertPirAttribute2RuntimeAttribute for PP-OCRv5 with oneDNN.
                enable_mkldnn=self.config.enable_mkldnn,
            )
        except Exception as exc:  # pragma: no cover - model/runtime dependent
            raise PaddleOcrUnavailable(f"Cannot initialize PaddleOCR: {type(exc).__name__}: {exc}") from exc
        return self._pipeline

    def recognize_image(self, image: Any) -> list[tuple[str, float | None]]:
        pipeline = self._load()
        try:
            prediction = pipeline.predict(image)
        except AttributeError:  # PaddleOCR 2.x compatibility
            prediction = pipeline.ocr(image, cls=self.config.use_orientation)
        return texts_from_prediction(prediction)


class PaddleStructureOcr:
    def __init__(self, config: PaddleConfig | None = None) -> None:
        self.config = config or PaddleConfig()
        self._pipeline: Any = None

    def _load(self) -> Any:
        if self._pipeline is not None:
            return self._pipeline
        try:
            from paddleocr import PPStructureV3
        except Exception as exc:  # pragma: no cover - environment dependent
            raise PaddleOcrUnavailable("PP-StructureV3 is unavailable") from exc
        self._pipeline = PPStructureV3(
            lang="vi",
            use_doc_orientation_classify=self.config.use_orientation,
            use_doc_unwarping=self.config.use_unwarping,
            use_textline_orientation=self.config.use_orientation,
            device=self.config.device,
            enable_mkldnn=self.config.enable_mkldnn,
        )
        return self._pipeline

    def recognize_image(self, image: Any) -> str:
        results = list(self._load().predict(image))
        markdown: list[str] = []
        for result in results:
            value = getattr(result, "markdown", None)
            if isinstance(value, dict):
                value = value.get("markdown_text") or value.get("text")
            if isinstance(value, str) and value.strip():
                markdown.append(value.strip())
        return "\n\n".join(markdown)


def render_pdf_page(pdf_path: str | Path, page_index: int, *, dpi: int = 250) -> Any:
    """Render one zero-based PDF page as an RGB numpy array."""

    try:
        import pymupdf as fitz
        import numpy as np
        from PIL import Image
    except Exception as exc:  # pragma: no cover - dependency environment
        raise PaddleOcrUnavailable(f"Missing page render dependency: {type(exc).__name__}") from exc
    with fitz.open(str(pdf_path)) as doc:
        page = doc.load_page(page_index)
        pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72.0, dpi / 72.0), alpha=False)
        image = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        return np.asarray(image)


def extract_pages_with_paddle(
    pdf_path: str | Path,
    page_numbers: Iterable[int],
    *,
    config: PaddleConfig | None = None,
    structure_pages: set[int] | None = None,
) -> ExtractedDocument:
    """OCR selected one-based pages, using PP-StructureV3 only where requested."""

    cfg = config or PaddleConfig()
    ocr = PaddlePageOcr(cfg)
    structure = PaddleStructureOcr(cfg) if structure_pages else None
    warnings: list[str] = []
    blocks: list[ExtractBlock] = []
    for page_number in page_numbers:
        image = render_pdf_page(pdf_path, page_number - 1, dpi=cfg.dpi)
        method = "paddleocr"
        text = ""
        if structure is not None and page_number in (structure_pages or set()):
            try:
                text = structure.recognize_image(image)
                method = "ppstructure"
            except Exception as exc:
                warnings.append(f"page_{page_number}:ppstructure_fallback:{type(exc).__name__}")
        if not text:
            rows = ocr.recognize_image(image)
            text = "\n".join(row[0] for row in rows).strip()
        if not text:
            warnings.append(f"page_{page_number}:paddle_empty")
        blocks.append(
            ExtractBlock(
                text=text,
                page=page_number,
                method=method,  # type: ignore[arg-type]
                block_type="page",
            )
        )
    doc = ExtractedDocument(
        source_file=str(pdf_path),
        method="page_auto",
        blocks=blocks,
        warnings=warnings,
    )
    doc.quality = evaluate_text_layer_quality(doc)
    return doc
