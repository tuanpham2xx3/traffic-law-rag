from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

FILES = {
    "controller_status": "reports/question-pool-semantic-stage-v1/status.json",
    "controller_decisions": "reports/question-pool-semantic-stage-v1/decisions.jsonl",
    "semantic_accounting": "reports/question-pool-semantic-stage-v1/semantic-accounting.jsonl",
    "registry": "reports/question-pool-reconciliation-v2/registry.jsonl",
    "label_ledger": "reports/question-pool-current-label-ledger-v2/per-question-ledger.jsonl",
    "label_manifest": "reports/question-pool-current-label-ledger-v2/manifest-v1.json",
    "source_token_proof": "reports/question-pool-supported-split-proof-v1/per-question-source-token-proof.jsonl",
    "quarantined40": "reports/question-pool-supported-split-proof-v1/quarantined40.jsonl",
    "split_v6_summary": "reports/question-pool-split-resolution-v6/summary.json",
    "split_v6_ledger": "reports/question-pool-split-resolution-v6/split-ledger.jsonl",
    "split_v6_jobs": "reports/question-pool-split-resolution-v6/relation-resolution-jobs.jsonl",
    "split_v6_manifest": "reports/question-pool-split-resolution-v6/manifest.json",
    "wave24_split_decisions": "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/split-decisions.json",
    "wave24_train": "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/train.jsonl",
    "wave24_manifest": "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/amendment-harness-v1/source-relative-wave24-train-admission-v2/manifest.json",
    "relations_v2_family": "reports/reranker-source-correction-20261027/relations-v2/family-decisions.json",
    "relations_v2_summary": "reports/reranker-source-correction-20261027/relations-v2/summary.json",
    "relations_v2_manifest": "reports/reranker-source-correction-20261027/relations-v2/manifest.json",
    "coverage_progress": "reports/question-pool-source-coverage-risk-closure-v1/semantic-remaining-v53-codex/root-progress-audit-v1.json",
}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(name: str):
    return json.loads((ROOT / FILES[name]).read_text(encoding="utf-8"))


def read_jsonl(name: str):
    return [json.loads(line) for line in (ROOT / FILES[name]).read_text(encoding="utf-8").splitlines() if line.strip()]


def main() -> None:
    status = read_json("controller_status")
    decisions = read_jsonl("controller_decisions")
    accounting = read_jsonl("semantic_accounting")
    registry = read_jsonl("registry")
    labels = read_jsonl("label_ledger")
    source_proof = read_jsonl("source_token_proof")
    q40 = read_jsonl("quarantined40")
    split_summary = read_json("split_v6_summary")
    split_v6 = read_jsonl("split_v6_ledger")
    jobs = read_jsonl("split_v6_jobs")
    wave24_decisions = json.loads((ROOT / FILES["wave24_split_decisions"]).read_text(encoding="utf-8"))
    wave24_train = read_jsonl("wave24_train")
    relation_families = read_json("relations_v2_family")
    relation_summary = read_json("relations_v2_summary")
    coverage = read_json("coverage_progress")["coverage"]

    pending_semantic = [row for row in accounting if row["semantic_disposition"] == "supported_pending_labels_split"]
    pending_ids = {row["id"] for row in pending_semantic}
    label_ids = {row["id"] for row in labels}
    q40_ids = {row["id"] for row in q40}
    proof_ids = {row["id"] for row in source_proof}
    registry_by_id = {row["id"]: row for row in registry}
    proof_by_id = {row["id"]: row for row in source_proof}
    split_by_chunk = {row["chunk_id"]: row for row in wave24_decisions}
    family_counts = Counter(row["canonical_family"] for row in q40)
    split_status_counts = Counter(row["split_status"] for row in q40)
    exact_chunk_checks = []
    for row in q40:
        witnesses = proof_by_id[row["id"]]["split_witnesses"]
        for witness in witnesses:
            decision = split_by_chunk.get(witness["chunk_id"])
            exact_chunk_checks.append({"question_id": row["id"], "chunk_id": witness["chunk_id"],
                "canonical_family": witness["canonical_family"],
                "wave24_split": decision.get("split") if decision else None,
                "wave24_component_id": decision.get("component_id") if decision else None,
                "wave24_reason": decision.get("reason") if decision else "missing_exact_chunk_decision"})
    assert len(decisions) == 483 and len(pending_semantic) == 178
    assert len(registry) == 661 and len(labels) == 138 and len(source_proof) == 178 and len(q40) == 40
    assert label_ids <= pending_ids and q40_ids <= pending_ids and label_ids.isdisjoint(q40_ids)
    assert label_ids | q40_ids == pending_ids
    assert all(row["label_stage_ready"] is True and row["minimum_two_met"] is True for row in labels)
    assert all(row["controller_admission"] is False and row["train_admitted"] is False for row in labels)
    assert all(row["source_gate_receipt"]["label_token_split_final_gate_pass"] is False for row in labels)
    assert split_status_counts == {"pending_relation_component": 24, "pending_component_split": 16}
    assert len(exact_chunk_checks) == 40 and all(row["wave24_split"] == "quarantine" for row in exact_chunk_checks)
    assert len(wave24_train) == 132

    q40_families = sorted(family_counts)
    relation_snapshot = {}
    train_rows_by_family = Counter(row["canonical_family"] for row in wave24_train)
    for family in q40_families:
        relation = relation_families.get(family)
        relation_snapshot[family] = {
            "question_count": family_counts[family],
            "pending_source_split_statuses": sorted({row["split_status"] for row in q40 if row["canonical_family"] == family}),
            "relations_v2_status": relation.get("status") if relation else None,
            "relations_v2_prior_splits": relation.get("prior_splits") if relation else None,
            "relations_v2_explicit_gold_members": relation.get("explicit_gold_members") if relation else None,
            "relations_v2_corrected_origin_members": relation.get("corrected_origin_members") if relation else None,
            "relations_v2_unassigned_current_members": relation.get("unassigned_current_members") if relation else None,
            "wave24_admitted_train_rows_same_family": train_rows_by_family[family],
        }

    decision_counts = Counter(row["decision"] for row in decisions)
    report = {
        "schema": "question-pool-final-reconciliation-audit-v54",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root (read-only reconciliation; no provider calls)",
        "denominators_are_separate": {
            "controller_questions": 661,
            "source_answer_units": 613,
            "warning": "The 613 source answer units are not 613 question IDs and the source denominator is not verified as the whole corpus. Do not combine the two percentages.",
        },
        "controller": {"gate": status["gate"], "verified_final_dispositions": status["verified_final_dispositions"],
            "pending_dispositions": status["pending_dispositions"], "retained_current_train": status["retained_current_train"],
            "decisions": dict(decision_counts), "train_ready": status["train_ready"]},
        "semantic_pending": {"count": len(pending_semantic), "label_ledger_rows": len(label_ids),
            "quarantined_for_split_rows": len(q40_ids), "exact_partition_verified": label_ids | q40_ids == pending_ids,
            "missing_from_current_label_ledger_ids": sorted(q40_ids)},
        "current_label_ledger_138": {"minimum_two_distinct_negative_flag": "138/138 true",
            "controller_admission": "0/138 true", "train_admitted": "0/138 true",
            "final_label_token_split_gate": "0/138 true",
            "interpretation": "These rows meet the ledger's local minimum-negative flag, but the independent final admission gate is still false; they are not TRAIN admissions."},
        "quarantined_40": {"count": len(q40), "split_statuses": dict(split_status_counts),
            "canonical_families": relation_snapshot, "wave24_exact_chunk_decisions": {
                "checked": len(exact_chunk_checks), "all_quarantine": all(row["wave24_split"] == "quarantine" for row in exact_chunk_checks),
                "rows": exact_chunk_checks},
            "split_v6_relation_jobs": len(jobs),
            "interpretation": "The 40 rows are not blocked by missing OCR facts; their exact source chunk decisions are quarantined. The relations-v2 family snapshot is a candidate rejudge artifact (train_admitted=0; old_split_modified=false) and does not override the wave24 exact chunk decisions or the frozen TRAIN file."},
        "source_coverage_613": {"reviewed": coverage["reviewed_units"], "supported": coverage["supported_units"],
            "unsupported": coverage["unsupported"], "non_normative_excluded": coverage["excluded_non_normative"],
            "pending": coverage["unreviewed_units"], "whole_corpus_denominator_verified": coverage["whole_corpus_denominator_verified"],
            "local_complete_bodies": coverage["complete_local_bodies"], "external_primary_pdf_bodies": coverage["external_primary_source_bodies"],
            "source_reviewed_bodies": coverage["source_reviewed_bodies"], "source_reviewed_percent": coverage["source_reviewed_percent_of_bodies"]},
        "next_action": "Resolve the 13 relation-component jobs from exact current document/source-group registry and protected Gold/heldout scope. Preserve quarantine unless a new hash-pinned derivative proves the effective group/split and exact chunk assignments; then build/rejudge labels for eligible rows and rerun final controller gate. Do not admit TRAIN from the 138-row local label flag or the 613-unit source review alone.",
        "train_admitted": False,
        "provider_calls": 0,
    }
    report_path = HERE / "reconciliation.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = {str(ROOT / rel): sha(ROOT / rel) for rel in FILES.values()}
    outputs = {"reconciliation.json": sha(report_path), "build_audit.py": sha(Path(__file__)),
        "verify_v54.py": sha(HERE / "verify_v54.py")}
    manifest = {"schema": "question-pool-final-reconciliation-audit-manifest-v1", "inputs": inputs,
        "outputs": outputs, "provider_calls": 0, "train_admitted": False}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"artifact": str(HERE.relative_to(ROOT)), "controller": "483/661", "semantic_pending": 178,
        "label_ledger_rows": 138, "split_quarantined": 40, "source_units_reviewed": "613/613 bounded",
        "whole_corpus_verified": False, "train_ready": False, "provider_calls": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
