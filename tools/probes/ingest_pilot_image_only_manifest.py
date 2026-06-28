"""Re-ingest manifest PDFs that have no text layer (scan) into _pilot with OCR (vie).

Uses the same ``ManifestEntry`` + ``process_one_pdf`` as ``python -m ingestion``.
Run from repo root::

    py -3 -m tools.probes.ingest_pilot_image_only_manifest
"""

from __future__ import annotations

from pathlib import Path

import pdfplumber

from traffic_corpus.ingestion.cli import load_manifest, process_one_pdf


def _image_only(pdf_path: Path) -> bool:
    with pdfplumber.open(pdf_path) as pdf:
        p0 = pdf.pages[0]
        words = p0.extract_words() or []
        text = (p0.extract_text() or "").strip()
    return not words and not text


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    raw = root / "data" / "laws" / "raw"
    manifest_path = root / "data" / "laws" / "corpus_v1_manifest.yaml"
    base_out = root / "data" / "laws" / "preprocessed" / "_pilot"

    entries = load_manifest(manifest_path)
    n = 0
    for e in entries:
        pdf_path = (raw / Path(e.relative_path)).resolve()
        if not pdf_path.is_file():
            print("skip missing:", pdf_path, flush=True)
            continue
        if not _image_only(pdf_path):
            continue
        stem = pdf_path.stem
        out_md = base_out / e.doc_id / f"{stem}.md"
        print("OCR ingest:", pdf_path.name, "->", out_md.relative_to(root), flush=True)
        rec = process_one_pdf(pdf_path=pdf_path, entry=e, out_md=out_md, dry_run=False)
        print(" ", rec.get("status"), "pages=", rec.get("pages"), "chars=", rec.get("chars"), flush=True)
        n += 1
    print("done,", n, "image-only PDF(s) processed", flush=True)


if __name__ == "__main__":
    main()
