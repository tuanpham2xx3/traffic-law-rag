"""Publish next-15 source review as immutable merged100 controller r3."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.question_controller_v2_next15 import build_next15_rows
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative
from tools.data.question_controller_v2_publish import publish_current_controller
from tools.data.verify_question_controller_current import verify_current_controller


TOKENIZER = Path("C:/PROJECT/GP-corpus-clean-v2/models/legal-reranker-v2-int8/tokenizer.json")
BASE = Path("reports/question-pool-controller-v2")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def publish_next15(root: Path, *, tokenizer_path: Path = TOKENIZER) -> dict[str, Any]:
    root = root.resolve()
    current = verify_current_controller(root)
    if not current["verified"] or current["counts"].get("train_admitted") != 15:
        raise ValueError(f"expected_verified_r2_fifteen_question_controller:{current}")
    pointer_path = root / BASE / "current-controller.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    if pointer.get("revision") != "current-merged100-r2":
        raise ValueError("unexpected_current_controller_revision")

    prior_paths = {key: root / pointer[key]
                   for key in ("controller_path", "train_dataset_path", "train_pairs_path", "registry_path")}
    prior_bytes = {key: path.read_bytes() for key, path in prior_paths.items()}
    prior_registry = json.loads(prior_bytes["registry_path"].decode("utf-8"))
    prior_train = [json.loads(line) for line in prior_bytes["train_dataset_path"].decode("utf-8").splitlines() if line.strip()]
    if len(prior_train) != 15:
        raise ValueError("r2_train_question_count_mismatch")
    carried = []
    for previous in prior_train:
        row = json.loads(json.dumps(previous, ensure_ascii=False))
        row["gate_results"]["controller_admission"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["blockers"] = ["awaiting_controller_publication"]
        row["assessment_status"] = "pilot_quality_gates_verified"
        row.pop("controller_admission_basis", None)
        carried.append(row)

    reviewed, review_receipt = build_next15_rows(root, tokenizer_path=tokenizer_path)
    admitted_or_blocked, evidence = build_admission_derivative(root, reviewed)
    gate_valid_rows = []
    blocked_review_rows = []
    for row in admitted_or_blocked:
        if row.get("gate_valid") is True:
            if row.get("source_valid") is not True or row.get("train_admitted") is not False:
                raise ValueError(f"next15_prepublication_gate_invalid:{row['id']}")
            row["assessment_status"] = "pilot_quality_gates_verified"
            gate_valid_rows.append(row)
        else:
            blockers = []
            gates = row.get("gate_results", {})
            for gate, code in (
                    ("source", "source_evidence_not_verified"),
                    ("unit", "bounded_unit_mapping_not_certified"),
                    ("labels", "candidate_labels_not_verified"),
                    ("pair384", "runtime_pair384_not_verified"),
                    ("split_witness", "exact_split_witness_missing_or_mismatch"),
                    ("protected_scope", "protected_scope_unverified")):
                if gates.get(gate) is not True:
                    blockers.append(code)
            if not blockers:
                raise ValueError(f"blocked_next15_row_has_no_failed_gate:{row['id']}")
            row["assessment_status"] = "source_reviewed_blocked"
            row["blockers"] = sorted(set(blockers))
            row["disposition"] = "BLOCKED"
            row["train_admitted"] = False
            row["gate_results"]["controller_admission"] = False
            blocked_review_rows.append(row)

    parents = [json.loads(line) for line in
               (root / "reports/unified37-merged100-v3/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    batch = build_lifecycle_batch(
        parents, [*carried, *gate_valid_rows], revision="merged100-r3",
        blocked_review_rows=blocked_review_rows)
    revision_dir = root / BASE / "merged100-r3"
    if revision_dir.exists():
        raise ValueError("merged100_r3_revision_already_exists")
    revision_dir.mkdir(parents=True)
    (revision_dir / "reviewed-next15.jsonl").write_bytes(_jsonl_bytes(admitted_or_blocked))
    (revision_dir / "reviewed-blocked.jsonl").write_bytes(_jsonl_bytes(blocked_review_rows))
    evidence_payload = {
        "report": evidence["report"],
        "derived_appendix_witnesses": evidence["report"]["derived_appendix_witnesses"],
        "split_witnesses": list(evidence["split_index"].values()),
        "protected_scope_evidence": evidence["protected_registry"],
        "relation_registry": evidence["relation_registry"],
        "provider_calls": 0, "gold_test_text_opened": False,
    }
    (revision_dir / "admission-evidence.json").write_bytes(_json_bytes(evidence_payload))
    (revision_dir / "review-receipt.json").write_bytes(_json_bytes(review_receipt))
    lifecycle_path = revision_dir / "questions.lifecycle-prepublication.jsonl"
    lifecycle_path.write_bytes(_jsonl_bytes(batch["lifecycle_rows"]))
    summary_path = revision_dir / "summary.json"
    summary_path.write_bytes(_json_bytes(batch["summary"]))
    inputs = (lifecycle_path, summary_path, revision_dir / "reviewed-next15.jsonl",
              revision_dir / "reviewed-blocked.jsonl", revision_dir / "admission-evidence.json",
              revision_dir / "review-receipt.json")
    manifest = {
        "schema": "question-controller-merged100-manifest-v1",
        "revision": "merged100-r3",
        "outputs": {path.name: _sha(path.read_bytes()) for path in inputs},
        "provider_calls": 0, "gold_test_text_opened": False,
    }
    (revision_dir / "manifest.json").write_bytes(_json_bytes(manifest))

    published = publish_current_controller(revision_dir, prior_registry,
                                           revision="current-merged100-r3")
    verification = verify_current_controller(root)
    if not verification["verified"]:
        raise ValueError(f"published_current_controller_verification_failed:{verification}")
    expected_train_count = 15 + len(gate_valid_rows)
    if verification["counts"].get("train_admitted") != expected_train_count:
        raise ValueError(f"published_admitted_question_count_mismatch:{verification['counts']}")
    for key, old_bytes in prior_bytes.items():
        if prior_paths[key].read_bytes() != old_bytes:
            raise ValueError(f"prior_r2_artifact_bytes_changed:{key}")
    return {
        "review_receipt": review_receipt,
        "new_question_ids": [row["id"] for row in admitted_or_blocked],
        "new_gate_valid_ids": [row["id"] for row in gate_valid_rows],
        "new_blocked_ids": [row["id"] for row in blocked_review_rows],
        "new_question_label_counts": {row["id"]: row["label_counts"] for row in reviewed},
        "admission_report": evidence["report"], "summary": published["summary"],
        "verification": verification, "previous_r2_bytes_preserved": True,
        "provider_calls": 0, "gold_test_text_opened": False,
    }


if __name__ == "__main__":
    result = publish_next15(Path.cwd())
    print(json.dumps(result, ensure_ascii=False, indent=2))
