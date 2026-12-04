"""Freeze a corrected, complete C-shard exposure review from adjudication receipts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from tools.data.all33_answer_units import ROOT, load_jsonl

V3 = ROOT / "reports/train432-pretrain-v3"
REVIEW_DIR = V3 / "07-train-exposure-reviews"
ORIGINAL = REVIEW_DIR / "reviewer-c.jsonl"
ADJUDICATION = REVIEW_DIR / "c-adjudication-v1.jsonl"
OUTPUT = REVIEW_DIR / "reviewer-c-corrected-v2.jsonl"
MANIFEST = REVIEW_DIR / "reviewer-c-corrected-v2.manifest.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    if OUTPUT.exists() or MANIFEST.exists():
        raise FileExistsError("immutable_correction_output_exists")
    original = load_jsonl(ORIGINAL)
    adjudications = load_jsonl(ADJUDICATION)
    by_pair = {(r["query_id"], r["candidate_id"]): r for r in original}
    if len(original) != 900 or len(by_pair) != len(original):
        raise ValueError("unexpected_or_duplicate_original_c_receipts")
    changed = 0
    for a in adjudications:
        key = (a["query_id"], a["candidate_id"])
        if key not in by_pair:
            raise ValueError(f"adjudication_pair_missing:{key}")
        r = by_pair[key]
        if r.get("passage_sha256") != a.get("passage_sha256"):
            raise ValueError(f"adjudication_hash_mismatch:{key}")
        if r.get("verdict") != a.get("original_verdict"):
            raise ValueError(f"adjudication_parent_verdict_mismatch:{key}")
        if r.get("supported_eval_fact_indices") != a.get("original_supported_eval_fact_indices"):
            raise ValueError(f"adjudication_parent_fact_indices_mismatch:{key}")
        revised = dict(r)
        revised["verdict"] = a["corrected_verdict"]
        revised["supported_eval_fact_indices"] = a["corrected_supported_eval_fact_indices"]
        revised["reason"] = a["reason"]
        revised["adjudication_source"] = "c-adjudication-v1"
        # In test-050 the relevant required fact is index 1 (the missing-list
        # conduct). Index 0 is the monetary range, which this passage does not state.
        if key == ("v3-test-050", "final::missing12-next50-045"):
            revised["supported_eval_fact_indices"] = [1]
            revised["reason"] = (
                "The amendment concerns passenger-list conduct for contract vehicles, "
                "touching eval required fact 1; it does not establish foreign-plate "
                "applicability or state the 1–2 million VND range."
            )
        if revised["supported_eval_fact_indices"] != r["supported_eval_fact_indices"] or revised["verdict"] != r["verdict"] or revised["reason"] != r["reason"]:
            changed += 1
        by_pair[key] = revised
    if len(adjudications) != 17 or changed == 0:
        raise ValueError("unexpected_adjudication_count_or_no_changes")
    rows = [by_pair[(r["query_id"], r["candidate_id"])] for r in original]
    OUTPUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    manifest = {
        "schema": "train432-train-exposure-review-c-corrected-v2",
        "parent_sha256": sha(ORIGINAL), "adjudication_sha256": sha(ADJUDICATION),
        "output_sha256": sha(OUTPUT), "receipt_count": len(rows),
        "adjudication_rows": len(adjudications), "rows_changed": changed,
        "correction_note": "Corrects two scope false positives and fixes the test-050 supported fact index to the conduct fact; original is preserved.",
        "evaluation_authorized": False, "train_admitted": False,
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
