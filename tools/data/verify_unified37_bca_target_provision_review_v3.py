"""Read-only verification for the BCA target-provision review v3."""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "reports/unified37-train-ready-controller-v1"
OUT = BASE / "bca-target-provision-review-v3"
AUDIT = BASE / "bca-target-quote-audit-v2"
SOURCES = ROOT / "data/laws/unified37/v1/sources.jsonl"
BUILDER = ROOT / "tools/data/build_unified37_bca_target_provision_review_v3.py"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    result = []
    for line_number, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            raise AssertionError(f"blank JSONL line: {line_number}")
        row = json.loads(raw)
        if json.dumps(row, ensure_ascii=False, separators=(",", ":")) != raw:
            raise AssertionError(f"non-canonical compact JSONL row: {line_number}")
        result.append(row)
    return result


def main() -> None:
    manifest = read_json(OUT / "manifest.json")
    assert manifest["schema"] == "unified37-bca-target-provision-review-manifest-v3"
    assert manifest["builder_sha256"] == sha(BUILDER.read_bytes())
    assert set(manifest["outputs"]) == {"target-provision-review.jsonl", "inputs.json", "summary.json"}
    for name, expected in manifest["outputs"].items():
        assert sha((OUT / name).read_bytes()) == expected, f"output hash mismatch: {name}"

    inputs = read_json(OUT / "inputs.json")["inputs"]
    for rel, expected in inputs.items():
        path = ROOT / rel
        assert path.is_file(), f"missing pinned input: {rel}"
        assert sha(path.read_bytes()) == expected, f"input hash mismatch: {rel}"

    source_rows = [json.loads(x) for x in SOURCES.read_text(encoding="utf-8").splitlines() if x.strip()]
    source_index = {r["instrument_id"]: r for r in source_rows}
    audit_rows = [json.loads(x) for x in (AUDIT / "target-bindings.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    audit_index = {r["edge_id"]: r for r in audit_rows}
    rows = read_jsonl(OUT / "target-provision-review.jsonl")
    assert len(rows) == 20
    assert len({r["edge_id"] for r in rows}) == 20
    assert {r["edge_id"] for r in rows} <= set(audit_index)

    expected_counts = Counter({
        "ADDITION_ABSENT_FROM_SELECTED_ORIGINAL_ONLY_LATER_EDITION_PENDING": 8,
        "ORIGINAL_TARGET_PROVISION_LOCATOR_BOUND_LATER_EDITION_PENDING": 8,
        "BOUND_ORIGINAL_APPENDIX_ID_ONLY_PAYLOAD_QUARANTINED": 4,
    })
    actual_counts = Counter(r["disposition"] for r in rows)
    assert actual_counts == expected_counts, actual_counts

    visual_manifest = read_json(OUT / "rendered-pages.json")
    assert visual_manifest["review"]["reviewer"] == "Codex /root"
    assert visual_manifest["review"]["scope"].startswith("Visual page-coordinate and target-context check only")
    visual_index = {}
    for page in visual_manifest["pages"]:
        key = (page["document"], page["pdf_part_local_page"])
        assert key not in visual_index
        visual_index[key] = page
        assert page["visual_verdict"] == "PASS_TARGET_CONTEXT"
        image = ROOT / page["render_path"]
        assert sha(image.read_bytes()) == page["render_sha256"]
        source_pdf = source_index[page["document"]]["pdf_bindings"][0]
        assert page["pdf_sha256"] == source_pdf["sha256"]
        assert 1 <= page["pdf_part_local_page"] <= source_pdf["page_count"]

    for row in rows:
        current = audit_index[row["edge_id"]]
        assert (row["operation"], row["target_doc"], row["target_provisions"], row["current_target_audit_status"]) == (
            current["operation"], current["target_doc"], current["target_provisions"], current["status"]
        )
        source = source_index[row["target_doc"]]
        binding = source["pdf_bindings"][0]
        assert row["selected_original_markdown_sha256"] == source["markdown_sha256"]
        assert row["selected_original_pdf_sha256"] == binding["sha256"]
        assert row["selected_original_pdf_path"] == binding["path"]
        assert row["selected_original_pdf_page_count"] == binding["page_count"]
        assert row["source_page_coordinate_system"] == "physical_pdf_part_local"

        is_appendix = row["target_provisions"][0].startswith("Phụ lục")
        if is_appendix:
            assert row["disposition"] == "BOUND_ORIGINAL_APPENDIX_ID_ONLY_PAYLOAD_QUARANTINED"
            assert row["original_target_scope_status"] == "APPENDIX_ID_FROM_RELATION_MARKER_ONLY_ORIGINAL_PDF_PAYLOAD_NOT_VISUALLY_REVIEWED"
            assert row["replacement_payload_verified"] is False
            assert row["pdf_visual_review_complete_for_scoped_article"] is False
        else:
            assert row["pdf_visual_review_complete_for_scoped_article"] is True
            for evidence in row["target_pages"]:
                assert evidence["visually_checked"] is True
                page = visual_index[(row["target_doc"], evidence["pdf_part_local_page"])]
                assert evidence["sha256"] == page["render_sha256"]
                assert evidence["render_path"] == page["render_path"]

        assert row["target_edition_fully_reconciled"] is False
        assert row["relation_closure_complete"] is False
        assert row["split_issued"] is False
        assert row["train_admitted"] is False
        assert row["provider_calls"] == 0

    summary = read_json(OUT / "summary.json")
    assert summary["schema"] == "unified37-bca-target-provision-review-v3"
    assert summary["target_rows_reviewed"] == 20
    assert summary["disposition_counts"] == dict(expected_counts)
    assert summary["pdf_visual_reviewed_article_rows"] == 16
    assert summary["appendix_payloads_verified"] == 0
    assert summary["target_edition_fully_reconciled"] is False
    assert summary["relation_closure_complete"] is False
    assert summary["train_admitted"] == 0
    assert summary["provider_calls"] == 0

    print("PASS BCA target-provision review v3: 20 rows (8 additions, 8 article locators, 4 appendix quarantines); 16/16 article rows visually bound to selected PDF pages; appendix payload verified 0/4; closure/edition/TRAIN remain false/0; provider calls 0")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"FAIL BCA target-provision review v3: {type(exc).__name__}: {exc}", file=sys.stderr)
        raise
