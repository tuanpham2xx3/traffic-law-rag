from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.data.question_pool_campaign import campaign_status, validate_receipts

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
CAMPAIGN = ROOT / "reports/question-pool-reconciliation-v2"
LEGACY = ROOT / "reports/question-pool-semantic-stage-v1"
OUT_DECISIONS = HERE / "decision-receipts-imported-v1.jsonl"
OUT_STAGES = HERE / "stage-receipts-imported-v1.json"
OUT_STATUS = HERE / "status-v1.json"
OUT_SUMMARY = HERE / "summary-v1.json"
OUT_MANIFEST = HERE / "manifest-v1.json"


def sha_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def json_file(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def jsonl_file(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def verify_manifest(folder: Path) -> None:
    manifest = json_file(folder / "manifest.json")
    for raw, expected in manifest["inputs"].items():
        path = Path(raw)
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"upstream_manifest_input_mismatch:{path}")
    for name, expected in manifest["outputs"].items():
        path = folder / name
        if not path.is_file() or sha(path) != expected:
            raise ValueError(f"upstream_manifest_output_mismatch:{path}")


def derive() -> dict:
    verify_manifest(CAMPAIGN)
    verify_manifest(LEGACY)
    registry = jsonl_file(CAMPAIGN / "registry.jsonl")
    decisions = jsonl_file(LEGACY / "decisions.jsonl")
    stage_receipts = json_file(LEGACY / "stage-receipts.json")
    by_id = {row["id"]: row for row in registry}
    if len(by_id) != 661 or len(decisions) != 483:
        raise ValueError("source_or_decision_inventory_mismatch")

    proof_files: dict[str, str] = {}
    for decision in decisions:
        row = by_id.get(decision.get("id"))
        if row is None or decision.get("row_sha256") != row.get("row_sha256"):
            raise ValueError(f"decision_row_binding_mismatch:{decision.get('id')}")
        proof = decision.get("proof") or {}
        proof_path = Path(proof.get("path") or "__missing__")
        if not proof_path.is_file() or sha(proof_path) != proof.get("sha256"):
            raise ValueError(f"decision_proof_hash_mismatch:{decision.get('id')}")
        proof_data = json_file(proof_path)
        if proof_data.get("id") != decision["id"] or proof_data.get("row_sha256") != decision["row_sha256"] or proof_data.get("decision") != decision["decision"]:
            raise ValueError(f"decision_proof_identity_mismatch:{decision['id']}")
        evidence = proof_data.get("evidence_manifest")
        if not isinstance(evidence, dict) or not evidence:
            raise ValueError(f"decision_evidence_manifest_missing:{decision['id']}")
        for raw, expected in evidence.items():
            path = Path(raw)
            if not path.is_file() or sha(path) != expected:
                raise ValueError(f"decision_evidence_hash_mismatch:{decision['id']}:{path}")
            proof_files[str(path.resolve())] = expected

    validated = validate_receipts(registry, decisions, ROOT)
    if validated["verified_decisions"] != 483 or validated["issues"]:
        raise ValueError(f"campaign_receipt_validation_failed:{validated['issues'][:5]}")
    inventory = {"registry": registry, "summary": json_file(CAMPAIGN / "inventory-summary.json")}
    status = campaign_status(inventory, decisions, stage_receipts, ROOT)
    expected_status = json_file(LEGACY / "status.json")
    for key in ("gate", "complete", "unique_questions", "retained_current_train", "verified_final_dispositions", "pending_dispositions", "registry_sha256", "decisions_sha256", "train_ready"):
        if status.get(key) != expected_status.get(key):
            raise ValueError(f"imported_status_disagrees_with_pinned_stage:{key}")
    return {
        "registry": registry,
        "decisions": decisions,
        "stage_receipts": stage_receipts,
        "status": status,
        "decision_counts": dict(Counter(row["decision"] for row in decisions)),
        "proof_files": proof_files,
    }


def build() -> None:
    result = derive()
    # Preserve the exact historical receipt bytes; no normalization or rewrite.
    OUT_DECISIONS.write_bytes((LEGACY / "decisions.jsonl").read_bytes())
    OUT_STAGES.write_bytes((LEGACY / "stage-receipts.json").read_bytes())
    OUT_STATUS.write_text(json.dumps(result["status"], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary = {
        "schema": "question-pool-controller-import-v1",
        "as_of": "2026-11-01",
        "reviewer": "Codex /root; deterministic receipt migration, no provider calls",
        "initial_inventory": 661,
        "decision_receipts_imported": 483,
        "decision_counts": result["decision_counts"],
        "retained_current_train": 132,
        "pending_dispositions": 178,
        "passed_stages": result["status"]["passed_stages"],
        "next_stage": result["status"]["next_stage"],
        "train_ready": False,
        "campaign_v2_mutated": False,
        "receipt_bytes_preserved": True,
        "proof_and_evidence_files_rehashed": len(result["proof_files"]),
        "status_note": "483 means 404 Gold/protected, 57 scope-quarantined and 22 source-quarantined; none of these 483 are new TRAIN admissions.",
    }
    OUT_SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    inputs = [
        CAMPAIGN / "manifest.json", CAMPAIGN / "registry.jsonl", CAMPAIGN / "inventory-summary.json",
        CAMPAIGN / "status.json",
        LEGACY / "manifest.json", LEGACY / "decisions.jsonl", LEGACY / "stage-receipts.json",
        LEGACY / "status.json", ROOT / "tools/data/question_pool_campaign.py",
        HERE / "build_v1.py", HERE / "verify_v1.py",
    ]
    # The legacy manifest chains the exact per-row proofs and evidence files.
    manifest = {
        "schema": "question-pool-controller-import-v1-manifest",
        "inputs": {str(path.resolve()): sha(path) for path in inputs},
        "proof_and_evidence_files_rehashed": result["proof_files"],
        "outputs": {path.name: sha(path) for path in (OUT_DECISIONS, OUT_STAGES, OUT_STATUS, OUT_SUMMARY)},
        "provider_calls": 0,
        "campaign_v2_mutated": False,
        "train_admitted": False,
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    build()
