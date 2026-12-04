"""Read-only, hash-pinned PDF binding audit for TRAIN431 eval-v2 source candidates.

This checks source-manifest joins, PDF hashes, page bounds, and whether the
candidate quote can be found in the PDF text layer. It does not claim visual
verification when a page is scanned or when extracted text does not match.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path
import argparse

from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[2]
SOURCE_MANIFEST = ROOT / "data/laws/unified37/v1/sources.jsonl"
CANDIDATES = ROOT / "reports/train431-question-roles-v1/03-topic-gap-source-review-v2/candidate-source-review.jsonl"
OUT = ROOT / "reports/train431-question-roles-v1/04-candidate-pdf-binding-audit-v1"


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold()
    text = re.sub(r"(?<=\w)-\s+(?=\w)", "", text)
    return re.sub(r"\s+", "", text)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidates", type=Path, default=CANDIDATES)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    candidates_path = args.candidates.resolve()
    out = args.output.resolve()
    if out.exists():
        raise SystemExit(f"Refusing to overwrite immutable audit output: {out}")
    if not SOURCE_MANIFEST.is_file() or not candidates_path.is_file():
        raise SystemExit("Required source manifest or candidate list is missing")

    manifest_rows = _jsonl(SOURCE_MANIFEST)
    source_by_markdown = {row["markdown_path"].replace("\\", "/"): row for row in manifest_rows}
    candidate_rows = _jsonl(candidates_path)
    reader_cache: dict[str, tuple[PdfReader, str]] = {}
    audit_rows: list[dict] = []

    for row in candidate_rows:
        markdown_path = row["source_md"].replace("\\", "/")
        source = source_by_markdown.get(markdown_path)
        result = {
            "unit_id": row["unit_id"],
            "instrument_id": row["instrument_id"],
            "component_id": row["component_id"],
            "source_md": markdown_path,
            "physical_pages": row.get("physical_pages") or [],
            "quote_sha256": row["quote_sha256"],
            "pdf_binding_status": "HOLD_NO_SOURCE_MANIFEST_MATCH",
            "pdf_text_status": "NOT_CHECKED",
            "visual_review_status": "NOT_REVIEWED_BY_THIS_AUDIT",
        }
        if source is None or not source.get("pdf_bindings"):
            audit_rows.append(result)
            continue

        binding = source["pdf_bindings"][0]
        pdf_path = (ROOT / "data/laws/unified37/v1" / binding["path"]).resolve()
        result.update({
            "pdf_relative_path": str(pdf_path.relative_to(ROOT)),
            "expected_pdf_sha256": binding["sha256"],
            "manifest_pdf_page_count": binding.get("page_count"),
            "page_coordinate_system": binding.get("page_coordinate_system"),
        })
        if not pdf_path.is_file():
            result["pdf_binding_status"] = "HOLD_PDF_MISSING"
            audit_rows.append(result)
            continue

        pdf_hash = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
        result["actual_pdf_sha256"] = pdf_hash
        if pdf_hash != binding["sha256"]:
            result["pdf_binding_status"] = "HOLD_PDF_HASH_MISMATCH"
            audit_rows.append(result)
            continue

        cache_key = str(pdf_path)
        if cache_key not in reader_cache:
            reader_cache[cache_key] = (PdfReader(str(pdf_path)), pdf_hash)
        reader, _ = reader_cache[cache_key]
        page_count = len(reader.pages)
        result["actual_pdf_page_count"] = page_count
        pages = result["physical_pages"]
        pages_valid = bool(pages) and all(isinstance(p, int) and 1 <= p <= page_count for p in pages)
        if not pages_valid:
            result["pdf_binding_status"] = "HOLD_PAGE_OUT_OF_BOUNDS"
            audit_rows.append(result)
            continue

        result["pdf_binding_status"] = "PASS_HASH_AND_PAGE_BOUNDS"
        page_texts = [reader.pages[p - 1].extract_text() or "" for p in pages]
        result["text_layer_chars_by_page"] = [len(text) for text in page_texts]
        if not any(text.strip() for text in page_texts):
            result["pdf_text_status"] = "NO_TEXT_LAYER_VISUAL_CHECK_REQUIRED"
        elif _norm(row["quote"]) and _norm(row["quote"]) in _norm(" ".join(page_texts)):
            result["pdf_text_status"] = "EXACT_NORMALIZED_QUOTE_IN_TARGET_PAGE"
        else:
            result["pdf_text_status"] = "TEXT_LAYER_PRESENT_QUOTE_NOT_EXACT"
        audit_rows.append(result)

    counts = Counter(r["pdf_binding_status"] for r in audit_rows)
    text_counts = Counter(r["pdf_text_status"] for r in audit_rows)
    summary = {
        "schema": "train431-candidate-pdf-binding-audit-v1",
        "candidate_rows": len(candidate_rows),
        "source_manifest_rows": len(manifest_rows),
        "binding_counts": dict(sorted(counts.items())),
        "pdf_text_counts": dict(sorted(text_counts.items())),
        "claim_scope": "Hash-pinned PDF identity and page-bound checks plus text-layer exact-search only; not a legal-validity finding and not visual review.",
        "authoring_authorized": False,
        "locked_test_content_read": False,
        "provider_calls": 0,
        "optimizer_steps": 0,
        "train_or_evaluation_mutations": 0,
    }
    out.mkdir(parents=True)
    (out / "candidate-pdf-bindings.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in audit_rows), encoding="utf-8"
    )
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# TRAIN431 evaluation-v2 candidate PDF binding audit",
        "",
        "This deterministic audit corrects an earlier workspace scan that missed ignored PDF files. It binds candidate rows through `data/laws/unified37/v1/sources.jsonl`, verifies the referenced PDF hash, checks physical-page bounds, and searches the PDF text layer for the exact normalized quote.",
        "",
        f"- Candidate units: **{len(candidate_rows)}**",
        f"- Hash and page-bound checks: **{counts.get('PASS_HASH_AND_PAGE_BOUNDS', 0)}/{len(candidate_rows)}**",
        f"- Exact quote found in target-page text layer: **{text_counts.get('EXACT_NORMALIZED_QUOTE_IN_TARGET_PAGE', 0)}**",
        f"- Scanned page(s), visual check still required: **{text_counts.get('NO_TEXT_LAYER_VISUAL_CHECK_REQUIRED', 0)}**",
        f"- Text layer present but exact quote not found: **{text_counts.get('TEXT_LAYER_PRESENT_QUOTE_NOT_EXACT', 0)}**",
        "",
        "This report does not certify source suitability, OCR correctness for scanned pages, amendment/current-law closure, semantic novelty, split eligibility, question authoring, or candidate-pool readiness. Visual status remains `NOT_REVIEWED_BY_THIS_AUDIT`; only a separate review receipt may change that status in a derivative.",
        "",
        "No locked test content was read. No provider calls, optimizer steps, question/pool authoring, or source/train/evaluation mutations occurred.",
        "",
    ]
    (out / "STATUS.md").write_text("\n".join(lines), encoding="utf-8")
    hashes = {name: hashlib.sha256((out / name).read_bytes()).hexdigest() for name in ("candidate-pdf-bindings.jsonl", "summary.json", "STATUS.md")}
    manifest = {
        "schema": "train431-candidate-pdf-binding-audit-manifest-v1",
        "input_hashes": {
            "source_manifest": hashlib.sha256(SOURCE_MANIFEST.read_bytes()).hexdigest(),
            "candidates": hashlib.sha256(candidates_path.read_bytes()).hexdigest(),
        },
        "output_hashes": hashes,
        "outputs": {name: str((out / name).resolve()) for name in hashes},
        "provider_calls": 0,
        "optimizer_steps": 0,
        "locked_test_content_read": False,
        "authoring_authorized": False,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if counts.get("PASS_HASH_AND_PAGE_BOUNDS", 0) == len(candidate_rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
