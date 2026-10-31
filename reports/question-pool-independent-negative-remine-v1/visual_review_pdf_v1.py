from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OCR = HERE / "pdf-page-ocr-v1.jsonl"
MATCHES = HERE / "pdf-passage-matches-v1.jsonl"
OUT = HERE / "pdf-visual-review-v1.jsonl"
SUMMARY = HERE / "summary-pdf-visual-review-v1.json"
MANIFEST = HERE / "manifest-pdf-visual-review-v1.json"
IMAGE_DIR = HERE / "pdf-visual-pages-v1"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    ocr = load(OCR)
    matches = load(MATCHES)
    low_pages = {
        (r["source_pdf"], page)
        for r in matches
        if r["match_bucket"] == "low_lt_0_75"
        for page in r["pdf_pages_checked"]
    }
    pages = {(r["source_pdf"], r["page"]): r for r in ocr}
    assert len(low_pages) == 18
    rows = []
    IMAGE_DIR.mkdir(exist_ok=True)
    for key in sorted(low_pages):
        page = pages[key]
        image_name = f"{Path(key[0]).stem}-p{key[1]}.png"
        source_image = ROOT / "tmp/pdfs/negative-source-lowmatch" / image_name
        image = IMAGE_DIR / image_name
        assert source_image.is_file()
        shutil.copyfile(source_image, image)
        # Visual status is deliberately limited to page identity/content presence;
        # it does not claim a verbatim passage match or approve corpus source text.
        rows.append({
            "schema": "question-pool-negative-source-pdf-visual-review-v1",
            "source_pdf": key[0],
            "source_pdf_sha256": page["source_pdf_sha256"],
            "pdf_page": key[1],
            "pdf_page_count": page["pdf_page_count"],
            "render_pixel_sha256": page["render_pixel_sha256"],
            "ocr_text_sha256": page["ocr_text_sha256"],
            "rendered_image": image.relative_to(ROOT).as_posix(),
            "rendered_image_sha256": sha(image),
            "codex_visual_disposition": "page_present_and_mapping_plausible",
            "scope": "visual page presence/layout only; no exact quote or full OCR-fidelity certification",
            "source_approval": False,
            "controller_admission": False,
            "train_admitted": False,
        })
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows), encoding="utf-8")
    summary = {
        "schema": "question-pool-negative-source-pdf-visual-review-v1",
        "status": "PASS_VISUAL_PAGE_PRESENCE_ONLY; EXACT_PASSAGE_AND_SOURCE_APPROVAL_PENDING",
        "low_match_rows": sum(r["match_bucket"] == "low_lt_0_75" for r in matches),
        "unique_low_match_pages": len(rows),
        "unique_low_match_source_pdfs": len({r["source_pdf"] for r in rows}),
        "all_low_match_pages_visually_inspected": True,
        "visual_disposition": "all 18 pages are nonblank legal-document pages and the displayed page contents fit the mapped document/page context; low whole-passage token recall is not itself an OCR error verdict",
        "exact_passage_fidelity_certified": False,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    inputs = [OCR, MATCHES, HERE / "visual_review_pdf_v1.py"] + [ROOT / r["rendered_image"] for r in rows]
    manifest = {
        "schema": "question-pool-negative-source-pdf-visual-review-v1-manifest",
        "inputs": {p.relative_to(ROOT).as_posix(): sha(p) for p in inputs},
        "outputs": {p.name: sha(p) for p in (OUT, SUMMARY)},
        "reviewer": "Codex /root",
        "provider_calls": 0,
        "source_approval_gate_pass": False,
        "controller_admission": False,
        "train_admitted": False,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
