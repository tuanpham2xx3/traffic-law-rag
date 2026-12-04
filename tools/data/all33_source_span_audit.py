"""Independently audit all inventory spans against the pinned source bytes."""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl, normalized, sha_bytes, write_stage


def audit_spans(units: list[dict], source_root: Path) -> dict:
    sources = defaultdict(list)
    for unit in units:
        sources[unit["source_md"]].append(unit)
    errors = []
    for relpath, rows in sources.items():
        raw = (source_root / relpath).read_bytes()
        text = raw.decode("utf-8-sig")
        digest = sha_bytes(raw)
        cursor = 0
        for unit in sorted(rows, key=lambda row: row["char_start"]):
            start, end = unit["char_start"], unit["char_end"]
            reason = None
            if unit["source_sha256"] != digest:
                reason = "source_hash_mismatch"
            elif start < cursor or end <= start:
                reason = "overlapping_or_invalid_span"
            elif normalized(text[cursor:start]):
                reason = "unaccounted_source_content_before_span"
            elif text[start:end] != unit["raw_quote"] or sha_bytes(unit["raw_quote"].encode()) != unit["quote_sha256"]:
                reason = "exact_quote_or_span_hash_mismatch"
            elif normalized(unit["raw_quote"]) != unit["quote"]:
                reason = "display_quote_normalization_mismatch"
            elif unit["disposition"] == "eligible":
                ceiling = max((binding.get("page_count") or 0 for binding in unit["pdf_bindings"]), default=0)
                if not unit["physical_pages"] or any(page < 1 or (ceiling and page > ceiling) for page in unit["physical_pages"]):
                    reason = "physical_pdf_page_out_of_bounds"
                elif unit["point"] and not unit["inherited_clause_context"]:
                    reason = "missing_inherited_clause_context"
                elif not unit["article"]:
                    reason = "eligible_unit_has_no_legal_parent"
            if reason:
                errors.append({"unit_id": unit["unit_id"], "source_md": relpath, "reason": reason})
            cursor = end
        if normalized(text[cursor:]):
            errors.append({"source_md": relpath, "reason": "unaccounted_source_content_after_last_span"})
    return {"schema": "all33-source-span-audit-v1", "passed": not errors,
            "units_checked": len(units), "source_files_checked": len(sources),
            "error_count": len(errors), "error_types": dict(Counter(row["reason"] for row in errors)),
            "errors": errors, "pdf_visual_fidelity_certified": False,
            "scope": "Exact current Markdown bytes, complete span accounting, inherited clause context presence and PDF page bounds."}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=ROOT / "reports/all33-coverage-v2-r4")
    parser.add_argument("--source-root", type=Path, default=ROOT / "data/laws/unified37/v1")
    args = parser.parse_args()
    path = args.base / "02-answer-units/answer-units.jsonl"
    result = audit_spans(load_jsonl(path), args.source_root)
    write_stage(args.base / "09-independent-span-audit", {"audit.json": result},
                schema="all33-source-span-audit-manifest-v1", inputs=[path, Path(__file__)], passed=result["passed"])
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not result["passed"]:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
