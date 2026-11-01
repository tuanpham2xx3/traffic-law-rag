"""Reconcile three unit-map gaps and publish the complete next-15 batch r4."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.question_controller_v2_next15 import PINS, build_next15_rows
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


def publish_next15_r4(root: Path, *, tokenizer_path: Path = TOKENIZER) -> dict[str, Any]:
    root = root.resolve()
    current = verify_current_controller(root)
    if not current["verified"] or current["counts"].get("train_admitted") != 27:
        raise ValueError(f"expected_verified_r3_twenty_seven_question_controller:{current}")
    pointer_path = root / BASE / "current-controller.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    if pointer.get("revision") != "current-merged100-r3":
        raise ValueError("unexpected_current_controller_revision")

    previous_paths = {key: root / pointer[key]
                      for key in ("controller_path", "train_dataset_path", "train_pairs_path", "registry_path")}
    previous_bytes = {key: path.read_bytes() for key, path in previous_paths.items()}
    previous_registry = json.loads(previous_bytes["registry_path"].decode("utf-8"))
    previous_train = [json.loads(line) for line in previous_bytes["train_dataset_path"].decode("utf-8").splitlines() if line.strip()]
    if len(previous_train) != 27:
        raise ValueError("r3_train_question_count_mismatch")
    selected_ids = set(PINS)
    existing_batch_ids = {row["id"] for row in previous_train} & selected_ids
    if len(existing_batch_ids) != 12:
        raise ValueError(f"r3_next15_intermediate_batch_mismatch:{sorted(existing_batch_ids)}")
    carry_source = [row for row in previous_train if row["id"] not in selected_ids]
    if len(carry_source) != 15:
        raise ValueError("r3_prior_r2_train_rows_missing")
    carried = []
    for source in carry_source:
        row = json.loads(json.dumps(source, ensure_ascii=False))
        row["gate_results"]["controller_admission"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["blockers"] = ["awaiting_controller_publication"]
        row["assessment_status"] = "pilot_quality_gates_verified"
        row.pop("controller_admission_basis", None)
        carried.append(row)

    reviewed, review_receipt = build_next15_rows(root, tokenizer_path=tokenizer_path)
    if review_receipt.get("question_count") != 15:
        raise ValueError("next15_review_count_invalid")
    admitted_rows, evidence = build_admission_derivative(root, reviewed)
    if len(admitted_rows) != 15 or any(row.get("gate_valid") is not True for row in admitted_rows):
        failed = [{"id": row.get("id"), "blockers": row.get("blockers"),
                   "gates": row.get("gate_results")} for row in admitted_rows if row.get("gate_valid") is not True]
        raise ValueError(f"next15_not_fully_gate_valid:{failed}")
    for row in admitted_rows:
        if row.get("source_valid") is not True or row.get("train_admitted") is not False:
            raise ValueError(f"next15_prepublication_gate_invalid:{row['id']}")
        row["assessment_status"] = "pilot_quality_gates_verified"

    parents = [json.loads(line) for line in
               (root / "reports/unified37-merged100-v3/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    batch = build_lifecycle_batch(parents, [*carried, *admitted_rows], revision="merged100-r4")
    revision_dir = root / BASE / "merged100-r4"
    if revision_dir.exists():
        raise ValueError("merged100_r4_revision_already_exists")
    revision_dir.mkdir(parents=True)
    (revision_dir / "reviewed-next15.jsonl").write_bytes(_jsonl_bytes(admitted_rows))
    (revision_dir / "manual-unit-crosswalk-reviews.jsonl").write_bytes(
        _jsonl_bytes(review_receipt["manual_unit_crosswalk_reviews"]))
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
    output_paths = (lifecycle_path, summary_path, revision_dir / "reviewed-next15.jsonl",
                    revision_dir / "manual-unit-crosswalk-reviews.jsonl",
                    revision_dir / "admission-evidence.json", revision_dir / "review-receipt.json")
    manifest = {
        "schema": "question-controller-merged100-manifest-v1", "revision": "merged100-r4",
        "outputs": {path.name: _sha(path.read_bytes()) for path in output_paths},
        "provider_calls": 0, "gold_test_text_opened": False,
    }
    (revision_dir / "manifest.json").write_bytes(_json_bytes(manifest))

    published = publish_current_controller(revision_dir, previous_registry,
                                           revision="current-merged100-r4")
    verification = verify_current_controller(root)
    if not verification["verified"]:
        raise ValueError(f"published_current_controller_verification_failed:{verification}")
    if verification["counts"].get("train_admitted") != 30:
        raise ValueError(f"published_admitted_question_count_mismatch:{verification['counts']}")
    for key, old_bytes in previous_bytes.items():
        if previous_paths[key].read_bytes() != old_bytes:
            raise ValueError(f"prior_r3_artifact_bytes_changed:{key}")
    return {
        "new_question_ids": [row["id"] for row in admitted_rows],
        "manual_unit_reviews": len(review_receipt["manual_unit_crosswalk_reviews"]),
        "admission_report": evidence["report"], "summary": published["summary"],
        "verification": verification, "previous_r3_bytes_preserved": True,
        "provider_calls": 0, "gold_test_text_opened": False,
    }


if __name__ == "__main__":
    print(json.dumps(publish_next15_r4(Path.cwd()), ensure_ascii=False, indent=2))
