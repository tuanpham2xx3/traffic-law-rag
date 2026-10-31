from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
REGISTRY = ROOT / "reports/question-pool-reconciliation-v2/registry.jsonl"
IMPORTED = ROOT / "reports/question-pool-controller-import-v1/decision-receipts-imported-v1.jsonl"
IMPORTED_STAGES = ROOT / "reports/question-pool-controller-import-v1/stage-receipts-imported-v1.json"
IMPORTED_STATUS = ROOT / "reports/question-pool-controller-import-v1/status-v1.json"
SEMANTIC_LEDGER = ROOT / "reports/question-pool-semantic-stage-v1/semantic-accounting.jsonl"
SEMANTIC_STAGE = ROOT / "reports/question-pool-semantic-stage-v1/semantic-stage-proof.json"
SOURCE_STAGE = ROOT / "reports/question-pool-semantic-stage-v1/source-stage-proof.json"
POSITIVE_AUDIT = ROOT / "reports/question-pool-positive-source-audit-v1/positive-source-audit-v1.jsonl"
POSITIVE_AUDIT_MANIFEST = ROOT / "reports/question-pool-positive-source-audit-v1/manifest-v1.json"
V67_PACKAGE = ROOT / "reports/question-pool-independent-negative-remine-v1/negative-package-v67.jsonl"
V67_SUMMARY = ROOT / "reports/question-pool-independent-negative-remine-v1/summary-v67.json"
SOURCE_GATE = ROOT / "reports/question-pool-source-coverage-risk-closure-v1"
OUT_PROOFS = HERE / "proofs"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def load_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def save_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def save_rows(path: Path, values) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(v, ensure_ascii=False, sort_keys=True) + "\n" for v in values), encoding="utf-8")


def proof_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:24]


def main() -> None:
    import sys
    sys.path.insert(0, str(ROOT))
    from tools.data.question_pool_campaign import campaign_status, validate_receipts
    from tools.data.question_pool_admission_guard import load_source_gate

    # Enforce frozen source-gate pins before deriving any disposition.
    source_gate = load_source_gate(ROOT)
    registry = load_rows(REGISTRY)
    old_receipts = load_rows(IMPORTED)
    old_stages = json.loads(IMPORTED_STAGES.read_text(encoding="utf-8"))
    prior_status = campaign_status({"registry": registry, "summary": {"retained_current_train": 132}}, old_receipts, old_stages, ROOT)
    if (prior_status["verified_final_dispositions"], prior_status["pending_dispositions"], prior_status["next_stage"]) != (483, 178, "LABEL_TOKEN_SPLIT"):
        raise ValueError("prior_controller_checkpoint_drift")

    semantic = {r["id"]: r for r in load_rows(SEMANTIC_LEDGER)}
    positive_audit = {r["question_id"]: r for r in load_rows(POSITIVE_AUDIT)}
    v67 = {r["question_id"]: r for r in load_rows(V67_PACKAGE)}
    existing_ids = {r["id"] for r in old_receipts}
    pending = [r for r in registry if r["id"] not in existing_ids]
    if len(pending) != 178:
        raise ValueError("pending_inventory_drift")

    evidence_inputs = [REGISTRY, IMPORTED, IMPORTED_STAGES, IMPORTED_STATUS, SEMANTIC_LEDGER,
                      SEMANTIC_STAGE, SOURCE_STAGE, POSITIVE_AUDIT, POSITIVE_AUDIT_MANIFEST,
                      V67_PACKAGE, V67_SUMMARY, SOURCE_GATE / "source-block-ledger.jsonl",
                      SOURCE_GATE / "dataset-source-eligible138.jsonl", SOURCE_GATE / "source-input-verification.json"]
    input_hashes = {str(p.resolve()): sha(p) for p in evidence_inputs}
    new_decisions = []
    reasons = Counter()
    for row in pending:
        qid = row["id"]
        sem = semantic.get(qid)
        if sem is None or sem.get("semantic_disposition") != "supported_pending_labels_split":
            raise ValueError("not_supported_pending_labels_split:" + qid)
        if qid in v67:
            continue

        audit = positive_audit.get(qid)
        if row.get("current_admitted_membership_verified") is True:
            if audit is None or audit.get("exact_positive_train_decision") is not False or audit.get("train_admitted") is not False:
                raise ValueError("current_train_gap_without_exact_negative_admission_witness:" + qid)
            reason_code = audit["disposition"]
            if reason_code not in {"candidate_present_but_exact_train_admission_false", "source_candidate_absent_needs_edition_review"}:
                raise ValueError("unexpected_current_source_disposition:" + qid + ":" + str(reason_code))
            details = audit.get("exact_admission_decision_reasons") or []
            basis = "current exact positive source audit denies admission: " + reason_code + ("; " + ",".join(details) if details else "")
            reasons[reason_code] += 1
        else:
            if audit is not None and audit.get("exact_positive_train_decision") is True:
                raise ValueError("false_controller_membership_conflicts_with_exact_source_admission:" + qid)
            reason_code = "no_current_exact_train_admission_membership"
            basis = "selected source revision has no current admitted TRAIN membership; keep out of TRAIN pending a fresh source/split admission edition"
            reasons[reason_code] += 1

        proof = {
            "schema": "question-pool-label-token-split-source-quarantine-proof-v70",
            "id": qid,
            "row_sha256": row["row_sha256"],
            "decision": "quarantined_source",
            "reason_code": reason_code,
            "reason": basis,
            "current_admitted_membership_verified": row.get("current_admitted_membership_verified") is True,
            "source_chunk_id": row.get("source_chunk_id"),
            "source_family_claim": row.get("source_family_claim"),
            "selected_source_row_sha256": row.get("selected_revision", {}).get("raw_row_sha256"),
            "semantic_disposition": sem["semantic_disposition"],
            "positive_source_audit": audit,
            "evidence_manifest": input_hashes,
            "reviewer": "Codex /root",
            "provider_calls": 0,
            "train_admitted": False,
        }
        proof_path = OUT_PROOFS / (proof_id(qid) + ".json")
        save_json(proof_path, proof)
        new_decisions.append({
            "id": qid,
            "row_sha256": row["row_sha256"],
            "decision": "quarantined_source",
            "reviewer": "Codex /root",
            "reason": basis,
            "proof": {"path": str(proof_path.resolve()), "sha256": sha(proof_path)},
        })

    if len(new_decisions) != 112:
        raise ValueError(f"quarantine_decision_count:{len(new_decisions)}")
    combined = old_receipts + new_decisions
    receipt_validation = validate_receipts(registry, combined, ROOT)
    if receipt_validation["issues"] or receipt_validation["verified_decisions"] != 595 or len(receipt_validation["pending_ids"]) != 66:
        raise ValueError("receipt_validation_failed:" + json.dumps({k: receipt_validation[k] for k in ("verified_decisions", "issues", "pending_ids")}, ensure_ascii=False))

    registry_hash = digest(registry)
    decision_hash = digest(sorted(combined, key=lambda r: str(r.get("id"))))
    save_rows(HERE / "new-decisions-v70.jsonl", new_decisions)
    save_rows(HERE / "combined-decisions-v70.jsonl", combined)
    extended_evidence = input_hashes | {
        str((HERE / "new-decisions-v70.jsonl").resolve()): sha(HERE / "new-decisions-v70.jsonl"),
        str((HERE / "combined-decisions-v70.jsonl").resolve()): sha(HERE / "combined-decisions-v70.jsonl"),
    }
    extended_evidence.update({str(p.resolve()): sha(p) for p in OUT_PROOFS.glob("*.json")})
    old_source = json.loads(SOURCE_STAGE.read_text(encoding="utf-8"))
    source_proof = {**old_source,
        "decisions_sha256": decision_hash,
        "predecessor_sha256": registry_hash,
        "prior_source_stage_proof_sha256": sha(SOURCE_STAGE),
        "rebind_reason": "Same verified source/semantic dispositions; add 112 conservative source quarantines for pending rows without an exact current positive admission witness.",
        "evidence_manifest": old_source["evidence_manifest"] | extended_evidence,
    }
    save_json(HERE / "source-stage-proof-v70.json", source_proof)

    old_semantic = json.loads(SEMANTIC_STAGE.read_text(encoding="utf-8"))
    sem_proof = {**old_semantic,
        "decisions_sha256": decision_hash,
        "predecessor_sha256": sha(HERE / "source-stage-proof-v70.json"),
        "prior_semantic_stage_proof_sha256": sha(SEMANTIC_STAGE),
        "rebind_reason": "Semantic labels unchanged; source-split quarantine is a final conservative disposition for 112 rows.",
        "evidence_manifest": old_semantic["evidence_manifest"] | extended_evidence,
    }
    save_json(HERE / "semantic-stage-proof-v70.json", sem_proof)

    stage_receipts = {
        "SOURCE_REBIND": {"stage": "SOURCE_REBIND", "passed": True, "registry_sha256": registry_hash,
            "decisions_sha256": decision_hash, "predecessor_sha256": registry_hash,
            "proof": {"path": str((HERE / "source-stage-proof-v70.json").resolve()), "sha256": sha(HERE / "source-stage-proof-v70.json")}},
        "SEMANTIC_REVIEW": {"stage": "SEMANTIC_REVIEW", "passed": True, "registry_sha256": registry_hash,
            "decisions_sha256": decision_hash, "predecessor_sha256": sha(HERE / "source-stage-proof-v70.json"),
            "proof": {"path": str((HERE / "semantic-stage-proof-v70.json").resolve()), "sha256": sha(HERE / "semantic-stage-proof-v70.json")}},
    }
    save_json(HERE / "stage-receipts-v70.json", stage_receipts)
    status = campaign_status({"registry": registry, "summary": {"retained_current_train": 132}}, combined, stage_receipts, ROOT)
    if status["issues"] or status["verified_final_dispositions"] != 595 or status["pending_dispositions"] != 66 or status["next_stage"] != "LABEL_TOKEN_SPLIT":
        raise ValueError("controller_status_unexpected:" + json.dumps(status, ensure_ascii=False))
    save_json(HERE / "status-v70.json", status)
    summary = {
        "schema": "question-pool-label-token-split-v70",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root; no provider calls",
        "initial_inventory": 661,
        "prior_verified_dispositions": 483,
        "new_conservative_source_quarantines": len(new_decisions),
        "quarantine_reason_counts": dict(sorted(reasons.items())),
        "remaining_pending": 66,
        "remaining_pending_scope": "V67 positive package; source document/excerpt approval and final label-token-split receipts remain pending",
        "verified_final_dispositions": status["verified_final_dispositions"],
        "train_ready": False,
        "source_admission_changed": False,
        "controller_train_admissions_added": 0,
        "provider_calls": 0,
    }
    save_json(HERE / "summary-v70.json", summary)
    inputs = input_hashes | {str(HERE / "build_v70.py"): sha(HERE / "build_v70.py")}
    outputs = {str(p.relative_to(HERE)): sha(p) for p in sorted(HERE.rglob("*")) if p.is_file() and p.name != "manifest-v70.json"}
    save_json(HERE / "manifest-v70.json", {"schema": "question-pool-label-token-split-v70-manifest", "inputs": inputs,
        "outputs": outputs, "provider_calls": 0, "create_only": True,
        "train_admissions_added": 0, "source_admission_changed": False})
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
