"""Build a read-only, source-page-reviewed derivative for the 56 reserved scopes.

This receipt records bounded checks only. It never authorizes data admission,
evaluation, or training.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/train432-pretrain-v3/10-registered-effect-scope-review-v1/registered-effect-scope-review.json"
OUT = ROOT / "reports/train432-pretrain-v3/10-registered-effect-scope-review-v2"
TMP = ROOT / "tmp/train432-official-scope-review"

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def jdump(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def main() -> None:
    original = json.loads(BASE.read_text(encoding="utf-8"))
    d = json.loads(json.dumps(original))
    d["schema"] = "train432-registered-effect-scope-review-v2"
    d["decision"] = "PARTIAL_OFFICIAL_LOCATOR_SCREEN_NO_SELECTED_OVERLAP_SOURCE_CLOSURE_PENDING"
    d["summary"]["official_selected_locator_screen"] = "BOUNDED_PASS"
    d["summary"]["source_authority_assessed_for_bundle"] = False
    d["limitations"] = [
        "This is a bounded locator screen of named official amendment PDFs, not exhaustive legal-relation closure for the corpus.",
        "A selected article not found among the reviewed amendment locators means no direct overlap in those reviewed provisions; it is not proof of no indirect, delegated, or later legal effect.",
        "ND218/ND236/ND319 full PDFs were machine-OCR scanned in Vietnamese; only the cited pages/sections were manually inspected. OCR can miss or misread text.",
        "Official identity was verified for the downloaded signed amendment PDFs by official portal URL and recorded SHA-256. This does not certify the full unified37 corpus source authority or current-law validity.",
        "No scope disposition, question, split, label, admission, evaluation permission, or training permission is changed."
    ]
    for entry in d["official_amendment_records"]:
        source = entry["source_doc"]
        if source == "ND-184-2025":
            entry.update({
                "target_review": "OFFICIAL_SIGNED_PDF_PAGE_REVIEWED_FOR_ND151_SELECTED_ARTICLE_34_NO_OVERLAP",
                "official_pdf_url": "https://datafiles.chinhphu.vn/cpp/files/vbpq/2025/7/184-nd.signed.pdf",
                "official_pdf_sha256": "39b1de0315d85dd4ba33cc91c03a5c3480d0fcb204f52c0b77037b9785cb8048",
                "reviewed_pdf_pages": [45, 46],
                "review_basis": "ND184 Article 27 explicitly amends ND151 Articles 7, 10, 12, 27; named phrase replacements at Articles 11, 12, 33, 36, 25; repeals ND151 Article 6(3) and Article 8. No Article 34 target. The OCR occurrence at physical p.34 belongs to a different amendment section in the same instrument, not Article 27."
            })
        elif source == "ND-236-2026":
            entry.update({
                "target_review": "FULL_PDF_VIETNAMESE_OCR_SCREEN_NO_SELECTED_ARTICLE_34_TARGET_FOUND",
                "official_pdf_sha256": "7b89809792cc3656209b272918a2cd85f5997b3f84caf85a45868646661c9d4a",
                "reviewed_pdf_pages": "all 36 pages OCR; selected page 14 manually inspected for appendices/effective-date section",
                "review_basis": "Official amendment is expressly to ND151; scanned full PDF locator inventory has no direct target at selected Article 34. Machine OCR screening only; no exhaustive legal-effect certification."
            })
        elif source == "ND-319-2026":
            entry.update({
                "target_review": "OFFICIAL_SIGNED_PDF_PAGE_7_REVIEWED_NO_SELECTED_ARTICLE_34_TARGET",
                "official_pdf_sha256": "064c84ed8858cc0bfeff27c8512d09253fc2e8f91828ef63433116772c67dda4",
                "reviewed_pdf_pages": [7],
                "review_basis": "ND319 clause 5 identifies ND151 amendments/repeals: text at Article 1(4), Chapter V, repeal Articles 27-29, and phrase replacements at Article 10(3), Article 11(10), Article 12(5)(b). No Article 34 target. Effective 2027-07-01 (future as of this receipt date)."
            })
        elif source == "ND-218-2026":
            entry.update({
                "target_review": "OFFICIAL_SIGNED_PDF_PAGES_36_38_REVIEWED_NO_SELECTED_ND158_ARTICLE_OVERLAP",
                "official_pdf_sha256": "5dc73f63af285c3f7ec9c707922d31d7070c50d83153121e26ab10fb85d4d8d3",
                "reviewed_pdf_pages": [36, 37, 38],
                "review_basis": "ND218 Article 38 expressly targets ND158. Its phrase-replacement locators on pp.36-37, repeal locators on p.38, and appendix substitutions were inspected. No selected ND158 articles 31, 33, 38, 48, 52, 58, 75 occur as direct targets. The Article 38 heading is the amending instrument's own article number, not a target in ND158. Article 39's repeal of Article 31 belongs to ND144/2025, not ND158."
            })
    d["source_scan"] = {
        "method": "Tesseract Vietnamese traineddata, full-page OCR of official signed PDFs; targeted page-image review recorded per amendment above",
        "ocr_files": [],
        "official_pdfs": []
    }
    for name in ["ND-184-2025-vie-ocr.txt", "ND-218-2026-vie-ocr.txt", "ND-236-2026-vie-ocr.txt", "ND-319-2026-vie-ocr.txt"]:
        p = TMP / name
        d["source_scan"]["ocr_files"].append({"path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(p), "size_bytes": p.stat().st_size})
    for name, source, pages in [
        ("ND-184-2025.pdf", "ND-184-2025", 66),
        ("ND-218-2026.pdf", "ND-218-2026", 39),
        ("ND-236-2026.pdf", "ND-236-2026", 36),
        ("ND-319-2026.pdf", "ND-319-2026", 8),
    ]:
        p = TMP / name
        d["source_scan"]["official_pdfs"].append({"source_doc": source, "path": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": sha(p), "size_bytes": p.stat().st_size, "page_count": pages})
    OUT.mkdir(parents=True, exist_ok=False)
    report = OUT / "registered-effect-scope-review.json"
    jdump(report, d)
    manifest = {
        "schema": "train432-registered-effect-scope-review-v2-manifest",
        "passed": False,
        "decision": d["decision"],
        "files": [{"path": report.name, "sha256": sha(report), "size_bytes": report.stat().st_size}],
        "supersedes": str(BASE.relative_to(ROOT)).replace("\\", "/"),
        "scope_count": d["summary"]["reviewed_scope_count"],
        "source_effect_closure_complete": False,
        "evaluation_authorized": False,
        "model_training_authorized": False,
        "provider_calls": 0
    }
    jdump(OUT / "manifest.json", manifest)
    print(json.dumps({"output": str(OUT), "scope_count": manifest["scope_count"], "decision": manifest["decision"], "passed": False}, ensure_ascii=False))

if __name__ == "__main__":
    main()
