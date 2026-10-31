from __future__ import annotations

import hashlib
import json
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OCR = HERE / "pdf-page-ocr-v1.jsonl"
MATCHES = HERE / "pdf-passage-matches-v1.jsonl"
OUT = HERE / "pdf-visual-review-v1.jsonl"
SUMMARY = HERE / "summary-pdf-visual-review-v1.json"
MANIFEST = HERE / "manifest-pdf-visual-review-v1.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = ROOT / rel
        assert path.is_file() and sha(path) == expected, f"input_hash:{rel}"
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        assert path.is_file() and sha(path) == expected, f"output_hash:{name}"
    assert manifest["provider_calls"] == 0 and manifest["reviewer"] == "Codex /root"
    ocr = {(r["source_pdf"], r["page"]): r for r in load(OCR)}
    matches = load(MATCHES)
    rows = load(OUT)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    low = [r for r in matches if r["match_bucket"] == "low_lt_0_75"]
    expected_pages = {(r["source_pdf"], p) for r in low for p in r["pdf_pages_checked"]}
    assert len(low) == 42 and len(expected_pages) == 18
    indexed = {(r["source_pdf"], r["pdf_page"]): r for r in rows}
    assert set(indexed) == expected_pages
    for key, row in indexed.items():
        raw = ocr[key]
        pdf = Path(key[0])
        assert pdf.is_file() and sha(pdf) == raw["source_pdf_sha256"] == row["source_pdf_sha256"]
        assert row["render_pixel_sha256"] == raw["render_pixel_sha256"]
        assert row["ocr_text_sha256"] == raw["ocr_text_sha256"]
        assert row["codex_visual_disposition"] == "page_present_and_mapping_plausible"
        assert row["source_approval"] is False and row["controller_admission"] is False and row["train_admitted"] is False
        image = ROOT / row["rendered_image"]
        assert image.is_file() and sha(image) == row["rendered_image_sha256"]
        doc = fitz.open(pdf)
        try:
            assert len(doc) == row["pdf_page_count"] and 1 <= key[1] <= len(doc)
            pix = doc[key[1] - 1].get_pixmap(matrix=fitz.Matrix(3, 3), colorspace=fitz.csGRAY, alpha=False)
            assert hashlib.sha256(pix.samples).hexdigest() == row["render_pixel_sha256"], f"render_pixels:{key}"
        finally:
            doc.close()
    assert summary["all_low_match_pages_visually_inspected"] is True
    assert summary["unique_low_match_pages"] == 18 and summary["unique_low_match_source_pdfs"] == 8
    assert summary["exact_passage_fidelity_certified"] is False
    assert summary["source_approval_gate_pass"] is False and summary["controller_admission"] is False and summary["train_admitted"] is False
    print("PASS PDF visual review: 18/18 low-match pages are hash-bound and rerender-identical; page presence only, exact passage/source approval and controller/TRAIN remain blocked.")


if __name__ == "__main__":
    main()
