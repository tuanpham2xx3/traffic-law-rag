"""Audit exact Markdown-to-PDF page bindings for held evaluation scopes.

This creates a read-only locator audit. It does not clear scopes or authorize
evaluation/training, and it does not certify that a document is legally current.
"""
from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from pypdf import PdfReader

from tools.data.all33_answer_units import ROOT, load_jsonl, write_stage

V3 = ROOT / "reports/train432-pretrain-v3"
BUNDLE = ROOT / "reports/missing12-source-revision-bundle-v2"
SCREEN = V3 / "07-held-scope-exposure-screen-v1"
SCOPE_REVIEW = V3 / "07-held-scope-exposure-review-verification-e3334381366a"
OUT = V3 / "08-pdf-binding-feasibility-v1"
MARKDOWN_ROOT = ROOT / "data/laws/unified37/v1"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_and_build() -> tuple[dict, list[dict], list[Path]]:
    source_files_path = BUNDLE / "source-files.jsonl"
    source_manifest_path = BUNDLE / "manifest.json"
    bundle_manifest = json.loads(source_manifest_path.read_text(encoding="utf-8"))
    manifest_entry = next((f for f in bundle_manifest.get("files", [])
                           if f.get("path") == "source-files.jsonl"), None)
    if not manifest_entry or sha256(source_files_path) != manifest_entry.get("sha256"):
        raise ValueError("source_files_manifest_hash_mismatch")

    source_files = load_jsonl(source_files_path)
    by_markdown: dict[str, list[dict]] = {}
    for row in source_files:
        by_markdown.setdefault(str(row.get("markdown_path")), []).append(row)

    packets = load_jsonl(SCREEN / "review-packets.jsonl")
    dispositions = {
        row["scope_id"]: row["disposition"]
        for row in load_jsonl(SCOPE_REVIEW / "scope-dispositions.jsonl")
    }
    records: list[dict] = []
    errors: list[str] = []
    pdf_hash_pages: dict[str, int] = {}
    used_inputs: set[Path] = {
        source_files_path,
        source_manifest_path,
        SCREEN / "manifest.json",
        SCREEN / "review-packets.jsonl",
        SCOPE_REVIEW / "manifest.json",
        SCOPE_REVIEW / "scope-dispositions.jsonl",
    }

    for packet in packets:
        scope = packet["scope"]
        sid = str(scope["scope_id"])
        markdown_rel = str(scope["source_md"])
        matches = by_markdown.get(markdown_rel, [])
        if len(matches) != 1:
            errors.append(f"source_markdown_mapping_count:{sid}:{len(matches)}")
            continue
        source = matches[0]
        expected_source_sha = str(scope["source_sha256"])
        if source.get("markdown_sha256") != expected_source_sha:
            errors.append(f"source_markdown_sha_manifest_mismatch:{sid}")
            continue

        markdown_path = MARKDOWN_ROOT / markdown_rel
        if not markdown_path.is_file():
            errors.append(f"source_markdown_missing:{sid}:{markdown_path}")
            continue
        actual_markdown_sha = sha256(markdown_path)
        used_inputs.add(markdown_path)
        if actual_markdown_sha != expected_source_sha:
            errors.append(f"source_markdown_sha_disk_mismatch:{sid}")
            continue
        text = markdown_path.read_bytes().decode("utf-8")
        start, end = int(scope["char_start"]), int(scope["char_end"])
        raw_quote = str(scope["raw_quote"])
        if text[start:end] != raw_quote:
            errors.append(f"source_quote_offset_mismatch:{sid}")
            continue
        quote_sha = hashlib.sha256(raw_quote.encode("utf-8")).hexdigest()
        if quote_sha != scope.get("quote_sha256"):
            errors.append(f"source_quote_hash_mismatch:{sid}")
            continue

        bindings = source.get("pdf_bindings") or []
        unique_bindings: dict[tuple[str, int, str], dict] = {}
        for binding in bindings:
            key = (str(binding.get("sha256")), int(binding.get("page_count") or 0),
                   str(binding.get("page_coordinate_system")))
            unique_bindings[key] = binding
        if len(unique_bindings) != 1:
            errors.append(f"pdf_binding_identity_ambiguous:{sid}:{len(unique_bindings)}")
            continue
        binding = next(iter(unique_bindings.values()))
        pdf_sha = str(binding.get("sha256"))
        pdf_pages_manifest = int(binding.get("page_count") or 0)
        pdf_rel = str(binding.get("path") or "")
        pdf_path = BUNDLE / pdf_rel
        original_pdf = Path(str(binding.get("original_path") or ""))
        if not original_pdf.is_file():
            errors.append(f"original_pdf_missing:{sid}")
            continue
        if sha256(original_pdf) != pdf_sha:
            errors.append(f"original_pdf_sha_mismatch:{sid}")
            continue
        used_inputs.add(original_pdf)
        actual_pdf_pages = pdf_hash_pages.get(pdf_sha)
        if actual_pdf_pages is None:
            actual_pdf_pages = len(PdfReader(str(original_pdf)).pages)
            pdf_hash_pages[pdf_sha] = actual_pdf_pages
        if actual_pdf_pages != pdf_pages_manifest:
            errors.append(f"pdf_page_count_mismatch:{sid}:{actual_pdf_pages}:{pdf_pages_manifest}")
            continue
        pages = scope.get("physical_pages") or []
        if not pages or any(type(page) is not int or page < 1 or page > actual_pdf_pages for page in pages):
            errors.append(f"physical_page_out_of_bounds:{sid}:{pages}")
            continue

        records.append({
            "scope_id": sid,
            "scope_digest": packet["scope_digest"],
            "instrument_id": scope["instrument_id"],
            "unit_id": scope["unit_id"],
            "source_markdown": markdown_rel,
            "source_markdown_sha256": expected_source_sha,
            "source_quote_sha256": quote_sha,
            "source_char_start": start,
            "source_char_end": end,
            "pdf_path_in_source_bundle": pdf_rel,
            "original_pdf_path": str(original_pdf),
            "pdf_sha256": pdf_sha,
            "pdf_page_count": actual_pdf_pages,
            "page_coordinate_system": binding.get("page_coordinate_system"),
            "physical_pages": pages,
            "locator_gate": "PASS_EXACT_SOURCE_HASH_AND_PDF_PAGE_BOUNDS",
            "source_scope_disposition": dispositions.get(sid, "MISSING"),
            "evaluation_authorized": False,
            "current_law_certified": False,
        })

    counts = Counter(row["source_scope_disposition"] for row in records)
    summary = {
        "schema": "train432-scope-pdf-binding-audit-v1",
        "gate": "PASS_EXACT_HASH_AND_PAGE_BOUNDS" if not errors and len(records) == len(packets) else "HOLD_BINDING_AUDIT",
        "scope_count": len(packets),
        "verified_scope_count": len(records),
        "unique_pdf_count": len(pdf_hash_pages),
        "source_scope_dispositions": dict(counts),
        "errors": errors,
        "source_bundle_manifest_passed": bundle_manifest.get("passed"),
        "limitations": [
            "This verifies exact Markdown bytes, source quote offsets, source-file manifest mapping, PDF SHA-256 and physical page bounds.",
            "It does not certify official-source authority or current legal validity; source bundle approvals are not assessed.",
            "It does not close semantic aliases, amendment/repeal relations, split-family obligations, or authorize evaluation/training.",
        ],
        "evaluation_authorized": False,
        "train_admitted": False,
    }
    inputs = sorted(used_inputs | {SCREEN / "review-packets.jsonl", SCOPE_REVIEW / "scope-dispositions.jsonl"})
    return summary, records, inputs


def main() -> None:
    summary, records, inputs = verify_and_build()
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if summary["errors"]:
        raise SystemExit(2)
    write_stage(OUT, {"summary.json": summary, "scope-pdf-bindings.jsonl": records},
                schema=summary["schema"], inputs=inputs, passed=True)


if __name__ == "__main__":
    main()
