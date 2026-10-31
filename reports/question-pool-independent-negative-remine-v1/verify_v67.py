from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from tools.data.question_pool_current_admission import ready_row
from tools.data.question_pool_admission_guard import load_source_gate

PACKAGE = HERE / "negative-package-v67.jsonl"
SUMMARY = HERE / "summary-v67.json"
MANIFEST = HERE / "manifest-v67.json"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def jl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for rel, expected in manifest["inputs"].items():
        path = Path(rel) if Path(rel).is_absolute() else ROOT / rel
        assert path.is_file() and sha(path) == expected, f"input_hash:{rel}"
    for name, expected in manifest["outputs"].items():
        path = HERE / name
        assert path.is_file() and sha(path) == expected, f"output_hash:{name}"
    assert manifest["provider_calls"] == 0
    assert manifest["source_approval_gate_pass"] is False
    assert manifest["controller_admission"] is False and manifest["train_admitted"] is False

    rows = jl(PACKAGE)
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    gate = load_source_gate(ROOT)
    assert len(rows) == 66 and len({r["question_id"] for r in rows}) == 66
    new_count = old_count = 0
    reviewer_counts: Counter[str] = Counter()
    for row in rows:
        assert row["schema"] == "question-pool-negative-package-v67"
        assert row["controller_admission"] is False and row["train_admitted"] is False
        assert row["negative_source_approval_pending"] is True
        positive, negatives = row["positive"], row["negatives"]
        assert positive["exact_positive_train_decision"] is True
        assert len(negatives) == 2 and row["structural_readiness"]["ready"] is True
        for negative in negatives:
            assert negative["verdict"] == "negative" and negative["support"] == "none"
            assert negative["uncertain"] is False and negative["needs_external_context"] is False
            assert negative["fact_revision_sha256"] == positive["fact_revision_sha256"]
            assert negative["pair_tokens"] <= 384
            assert negative["source_group_id"] != positive["source_group_id"]
            assert negative["canonical_family"] != positive["canonical_family"]
            assert negative["source_document_approval"] == "pending_existing_document_review"
            source = gate.chunks.get(negative["chunk_id"])
            assert source is not None and source["train_admitted"] is True and source["split"] == "train"
            assert source.get("source_group_id") or source.get("component_id")
            assert source["canonical_family"] == negative["canonical_family"]
            reviewer_counts[negative["reviewer"]] += 1
            if negative["candidate_id"].endswith("independent-codex-v68::1") or "independent-codex-v68::2" in negative["candidate_id"]:
                receipt = negative["review_receipt"]
                assert receipt["reviewer"] == "Codex /root" and receipt["provider_calls"] == 0
                assert receipt["verdict"] == "negative" and receipt["uncertain"] is False
                new_count += 1
            else:
                assert isinstance(negative["review_receipt"], dict)
                old_count += 1
        structural = ready_row(
            {"id": positive["id"], "fact_revision_sha256": positive["fact_revision_sha256"], "query_complete": True, "pair_tokens": positive["positive_pair_tokens"]},
            {"protected": False, "source_group": positive["source_group_id"], "canonical_family": positive["canonical_family"]},
            [{"candidate_id": n["candidate_id"], "fact_revision_sha256": n["fact_revision_sha256"], "verified_negative": True,
              "uncertain": n["uncertain"], "needs_external_context": n["needs_external_context"], "support": n["support"],
              "pair_tokens": n["pair_tokens"], "visible_sha": n["visible_sha"],
              "source": {"protected": False, "source_group": n["source_group_id"], "canonical_family": n["canonical_family"]}}
             for n in negatives],
        )
        assert structural["ready"] is True
    assert (new_count, old_count) == (49, 83)
    assert summary["exact_positive_rows"] == summary["rows_passing_ready_row_structural_gate"] == 66
    assert summary["new_codex_reviewed_negatives"] == 49
    assert summary["retained_existing_independent_negatives"] == 83
    assert summary["excluded_existing_nonindependent_negatives"] == 49
    assert summary["source_approval_gate_pass"] is False and summary["controller_admission"] is False and summary["train_admitted"] is False
    assert dict(sorted(reviewer_counts.items())) == summary["reviewer_counts"]
    print("PASS V67: 66/66 exact-positive rows have two independent reviewed negatives and pass ready_row; 49 invalid same-source negatives excluded; source approval/controller/TRAIN remain blocked.")


if __name__ == "__main__":
    main()
