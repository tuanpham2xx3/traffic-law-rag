"""Render immutable, hash-bound official PDF pages for independent source review.

Optional OCR is navigation only: it cannot admit a legal event or certify coverage.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def prepare(manifest_path: Path, snapshot_root: Path, source_id: str,
            pages: list[int], output: Path, ocr: bool = False) -> dict:
    import fitz

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    matches = [r for r in manifest["sources"] if r["source_id"] == source_id]
    if len(matches) != 1:
        raise ValueError("unique source required")
    source = matches[0]
    if source.get("error") or not source.get("archive_path"):
        raise ValueError("source snapshot unavailable")
    root = snapshot_root.resolve()
    pdf = (root / source["archive_path"]).resolve()
    if not pdf.is_relative_to(root):
        raise ValueError("archive path outside snapshot root")
    raw = pdf.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != source.get("sha256") or not raw.startswith(b"%PDF-"):
        raise ValueError("source hash or PDF signature mismatch")
    with fitz.open(stream=raw, filetype="pdf") as document:
        if not pages or len(set(pages)) != len(pages) or any(p < 1 or p > len(document) for p in pages):
            raise ValueError("physical PDF page out of bounds or duplicate")
        output.mkdir(parents=True, exist_ok=False)
        records = []
        for page_number in pages:
            page = document[page_number - 1]
            path = output / f"p{page_number:03}.png"
            page.get_pixmap(matrix=fitz.Matrix(1.65, 1.65)).save(path)
            text = page.get_text()
            method = "pdf_text"
            if ocr and not text.strip():
                import pytesseract
                from PIL import Image
                text = pytesseract.image_to_string(Image.open(path), lang="vie+eng")
                method = "navigation_ocr_not_legal_evidence"
            records.append({"physical_page": page_number, "image": str(path),
                            "image_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            "navigation_text": text, "navigation_method": method})
        result = {"source_id": source_id, "source_url": source["url"],
                  "source_snapshot_sha256": digest, "physical_page_count": len(document),
                  "snapshot_manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
                  "pages": records, "review_status": "PENDING_INDEPENDENT_ORIGINAL_PDF_REVIEW",
                  "current_law_certified": False}
    with (output / "rendered-pages.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--snapshot-root", type=Path, required=True)
    parser.add_argument("--source-id", required=True)
    parser.add_argument("--pages", required=True, help="Physical pages, e.g. 1,14,15")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args()
    result = prepare(args.manifest, args.snapshot_root, args.source_id,
                     [int(p) for p in args.pages.split(",")], args.output, args.ocr)
    print(json.dumps({"source_id": result["source_id"], "rendered": len(result["pages"]),
                      "total_pages": result["physical_page_count"], "current_law_certified": False}))


if __name__ == "__main__":
    main()
