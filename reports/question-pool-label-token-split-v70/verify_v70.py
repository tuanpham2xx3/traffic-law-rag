from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from tools.data.question_pool_admission_guard import load_source_gate
from tools.data.question_pool_campaign import campaign_status, digest, validate_receipts


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    manifest = json.loads((HERE / "manifest-v70.json").read_text(encoding="utf-8"))
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        assert path.is_file() and sha(path) == expected, f"input_hash:{raw}"
    for rel, expected in manifest["outputs"].items():
        path = HERE / rel
        assert path.is_file() and sha(path) == expected, f"output_hash:{rel}"
    assert manifest["provider_calls"] == 0 and manifest["train_admissions_added"] == 0
    source_gate = load_source_gate(ROOT)
    registry = rows(ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl")
    old = rows(ROOT / "reports/question-pool-controller-import-v1/decision-receipts-imported-v1.jsonl")
    old_ids = {r["id"] for r in old}
    positive_audit = {r["question_id"]: r for r in rows(ROOT / "reports/question-pool-positive-source-audit-v1/positive-source-audit-v1.jsonl")}
    package = {r["question_id"]: r for r in rows(ROOT / "reports/question-pool-independent-negative-remine-v1/negative-package-v67.jsonl")}
    semantic = {r["id"]: r for r in rows(ROOT / "reports/question-pool-semantic-stage-v1/semantic-accounting.jsonl")}
    byid = {r["id"]: r for r in registry}
    pending = {r["id"] for r in registry} - old_ids
    expected_new = pending - set(package)
    new = rows(HERE / "new-decisions-v70.jsonl")
    assert len(expected_new) == 112 and {r["id"] for r in new} == expected_new
    combined = rows(HERE / "combined-decisions-v70.jsonl")
    assert len(combined) == 595 and {r["id"] for r in combined} == old_ids | expected_new
    reasons: Counter[str] = Counter()
    for decision in new:
        qid = decision["id"]
        row = byid[qid]
        audit = positive_audit.get(qid)
        sem = semantic[qid]
        assert sem["semantic_disposition"] == "supported_pending_labels_split"
        assert decision["decision"] == "quarantined_source" and decision["reviewer"] == "Codex /root"
        assert "current exact" in decision["reason"] or "no current admitted" in decision["reason"]
        proof_path = Path(decision["proof"]["path"])
        assert proof_path.is_file() and sha(proof_path) == decision["proof"]["sha256"]
        proof = json.loads(proof_path.read_text(encoding="utf-8"))
        assert proof["id"] == qid and proof["row_sha256"] == row["row_sha256"]
        assert proof["decision"] == "quarantined_source" and proof["train_admitted"] is False
        assert proof["reviewer"] == "Codex /root" and proof["provider_calls"] == 0
        assert proof["semantic_disposition"] == "supported_pending_labels_split"
        assert proof["positive_source_audit"] == audit
        if row["current_admitted_membership_verified"] is True:
            assert audit is not None and audit["exact_positive_train_decision"] is False and audit["train_admitted"] is False
            reason = audit["disposition"]
            assert reason in {"candidate_present_but_exact_train_admission_false", "source_candidate_absent_needs_edition_review"}
            assert proof["current_admitted_membership_verified"] is True
        else:
            assert audit is None or audit["exact_positive_train_decision"] is False
            reason = "no_current_exact_train_admission_membership"
            assert proof["current_admitted_membership_verified"] is False
        reasons[reason] += 1
        for path, expected in proof["evidence_manifest"].items():
            p = Path(path)
            assert p.is_file() and sha(p) == expected, f"row_evidence:{qid}:{path}"
    assert dict(sorted(reasons.items())) == {
        "candidate_present_but_exact_train_admission_false": 48,
        "no_current_exact_train_admission_membership": 63,
        "source_candidate_absent_needs_edition_review": 1,
    }
    assert set(package) == pending - expected_new and all(byid[q]["current_admitted_membership_verified"] is True for q in package)
    receipt_validation = validate_receipts(registry, combined, ROOT)
    assert receipt_validation["issues"] == [] and receipt_validation["verified_decisions"] == 595
    stages = json.loads((HERE / "stage-receipts-v70.json").read_text(encoding="utf-8"))
    status = campaign_status({"registry": registry, "summary": {"retained_current_train": 132}}, combined, stages, ROOT)
    saved = json.loads((HERE / "status-v70.json").read_text(encoding="utf-8"))
    assert status == saved
    assert status["verified_final_dispositions"] == 595 and status["pending_dispositions"] == 66
    assert status["next_stage"] == "LABEL_TOKEN_SPLIT" and status["train_ready"] is False
    summary = json.loads((HERE / "summary-v70.json").read_text(encoding="utf-8"))
    assert summary["new_conservative_source_quarantines"] == 112
    assert summary["quarantine_reason_counts"] == dict(sorted(reasons.items()))
    assert summary["controller_train_admissions_added"] == 0 and summary["source_admission_changed"] is False
    print("PASS V70: 112/112 source-quarantine receipts bind to exact current non-admission evidence; controller advances 483→595, with only the 66 V67 rows pending. No source split or TRAIN admission was changed.")


if __name__ == "__main__":
    main()
