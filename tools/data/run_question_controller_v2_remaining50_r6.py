"""Publish the source-checked remaining 50 as current controller r6."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.question_controller_v2_pilot5_admission import build_admission_derivative
from tools.data.question_controller_v2_publish import publish_current_controller
from tools.data.question_controller_v2_remaining50 import (
    CURRENT_REVISION,
)
from tools.data.question_controller_v2_remaining50 import build_remaining50_rows
from tools.data.verify_question_controller_current import verify_current_controller


BASE = Path("reports/question-pool-controller-v2")
PARENT = Path("reports/unified37-merged100-v3/questions.jsonl")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value: Any) -> bytes:
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def _jsonl_bytes(rows: list[dict[str, Any]]) -> bytes:
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True,
                              separators=(",", ":")) + "\n" for row in rows).encode("utf-8")


def publish_remaining50_r6(root: Path) -> dict[str, Any]:
    root = root.resolve()
    current = verify_current_controller(root)
    if not current["verified"] or current["counts"].get("train_admitted") != 50:
        raise ValueError(f"expected_verified_r5_fifty_question_controller:{current}")

    pointer_path = root / BASE / "current-controller.json"
    pointer_bytes = pointer_path.read_bytes()
    pointer = json.loads(pointer_bytes.decode("utf-8"))
    if pointer.get("revision") != "current-merged100-r5":
        raise ValueError("unexpected_current_controller_revision")

    parent_path = root / PARENT
    parent_bytes = parent_path.read_bytes()
    previous_paths = {key: root / pointer[key] for key in
                      ("controller_path", "train_dataset_path", "train_pairs_path", "summary_path", "registry_path")}
    previous_bytes = {key: path.read_bytes() for key, path in previous_paths.items()}
    previous_registry = json.loads(previous_bytes["registry_path"].decode("utf-8"))
    previous_train = [json.loads(line) for line in previous_bytes["train_dataset_path"].decode("utf-8").splitlines()
                      if line.strip()]
    if len(previous_train) != 50:
        raise ValueError("r5_train_question_count_mismatch")

    reviewed, blocked, review_receipt = build_remaining50_rows(root)
    if (len(reviewed) != 48 or len(blocked) != 2
            or review_receipt.get("selected_question_count") != 50
            or review_receipt.get("ocr_rerun") is not False):
        raise ValueError("remaining50_review_count_or_ocr_provenance_invalid")

    admitted_rows, evidence = build_admission_derivative(root, reviewed)
    if len(admitted_rows) != 48 or any(
        row.get("gate_valid") is not True or row.get("source_valid") is not True
        or row.get("train_admitted") is not False
        or row.get("gate_results", {}).get("controller_admission") is not False
        for row in admitted_rows
    ):
        raise ValueError("remaining50_exact_admission_gate_failed")
    for row in admitted_rows:
        row["assessment_status"] = "pilot_quality_gates_verified"

    carried = []
    for source in previous_train:
        row = copy.deepcopy(source)
        row["gate_results"]["controller_admission"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["blockers"] = ["awaiting_controller_publication"]
        row["assessment_status"] = "pilot_quality_gates_verified"
        row.pop("controller_admission_basis", None)
        carried.append(row)

    parents = [json.loads(line) for line in parent_bytes.decode("utf-8-sig").splitlines() if line.strip()]
    batch = build_lifecycle_batch(parents, [*carried, *admitted_rows],
                                  revision="merged100-r6", blocked_review_rows=blocked)
    if (batch["summary"].get("question_count") != 100
            or batch["summary"].get("pilot_gate_valid_count") != 98
            or batch["summary"].get("reviewed_blocked_count") != 2
            or batch["summary"].get("unreviewed_blocked_count") != 0):
        raise ValueError(f"remaining50_lifecycle_summary_mismatch:{batch['summary']}")

    revision_dir = root / BASE / "merged100-r6"
    image_dir = revision_dir / "source-page-images"
    if not image_dir.is_dir():
        raise ValueError("visually_reviewed_source_page_images_missing")
    existing_outputs = [p.name for p in revision_dir.iterdir() if p.is_file()]
    if existing_outputs:
        raise ValueError(f"r6_revision_output_already_exists:{existing_outputs}")

    lifecycle_path = revision_dir / "questions.lifecycle-prepublication.jsonl"
    summary_path = revision_dir / "summary.json"
    reviewed_path = revision_dir / "reviewed-next50.jsonl"
    units_path = revision_dir / "manual-unit-crosswalk-reviews.jsonl"
    candidates_path = revision_dir / "candidate-review-receipts.jsonl"
    admission_path = revision_dir / "admission-evidence.json"
    receipt_path = revision_dir / "review-receipt.json"
    lifecycle_path.write_bytes(_jsonl_bytes(batch["lifecycle_rows"]))
    summary_path.write_bytes(_json_bytes(batch["summary"]))
    reviewed_path.write_bytes(_jsonl_bytes(admitted_rows))
    units_path.write_bytes(_jsonl_bytes(review_receipt["unit_reviews"]))
    candidates_path.write_bytes(_jsonl_bytes(review_receipt["candidate_reviews"]))
    admission_payload = {
        "report": evidence["report"],
        "derived_appendix_witnesses": evidence["report"]["derived_appendix_witnesses"],
        "split_witnesses": list(evidence["split_index"].values()),
        "protected_scope_evidence": evidence["protected_registry"],
        "relation_registry": evidence["relation_registry"],
        "provider_calls": 0,
        "gold_test_text_opened": False,
    }
    admission_path.write_bytes(_json_bytes(admission_payload))
    review_receipt.update({
        "previous_controller_pointer_sha256": _sha(pointer_bytes),
        "previous_controller_revision": pointer["revision"],
        "previous_train_question_count": len(previous_train),
        "admission_gate_valid_count": len(admitted_rows),
        "admission_blocked_ids": [row["id"] for row in blocked],
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "ocr_rerun": False,
    })
    receipt_path.write_bytes(_json_bytes(review_receipt))

    output_paths = (lifecycle_path, summary_path, reviewed_path, units_path,
                    candidates_path, admission_path, receipt_path)
    image_hashes = {p.name: _sha(p.read_bytes()) for p in sorted(image_dir.glob("*.jpg"))}
    if image_hashes != review_receipt.get("source_page_image_sha256"):
        raise ValueError("source_page_image_manifest_mismatch")
    manifest = {
        "schema": "question-controller-merged100-manifest-v1",
        "revision": "merged100-r6",
        "outputs": {path.name: _sha(path.read_bytes()) for path in output_paths},
        "source_page_images": image_hashes,
        "parent_questions_sha256": _sha(parent_bytes),
        "previous_controller_pointer_sha256": _sha(pointer_bytes),
        "provider_calls": 0,
        "gold_test_text_opened": False,
        "ocr_rerun": False,
    }
    (revision_dir / "manifest.json").write_bytes(_json_bytes(manifest))

    published = publish_current_controller(revision_dir, previous_registry, revision=CURRENT_REVISION)
    verification = verify_current_controller(root)
    counts = verification.get("counts", {})
    if not verification.get("verified"):
        raise ValueError(f"published_current_controller_verification_failed:{verification}")
    if counts.get("train_admitted") != 98 or counts.get("blocked") != 2 or counts.get("train_pairs") != 455:
        raise ValueError(f"published_r6_counts_mismatch:{counts}")
    if parent_path.read_bytes() != parent_bytes:
        raise ValueError("merged100_parent_bytes_changed")
    for key, old_bytes in previous_bytes.items():
        if previous_paths[key].read_bytes() != old_bytes:
            raise ValueError(f"prior_r5_artifact_bytes_changed:{key}")

    return {
        "revision": CURRENT_REVISION,
        "new_reviewed_count": len(reviewed),
        "new_train_admitted_count": len(admitted_rows),
        "new_reviewed_blocked_count": len(blocked),
        "total_train_question_count": len(published["train_rows"]),
        "train_pair_count": len(published["train_pairs"]),
        "positive_pairs": sum(pair["label"] == 1.0 for pair in published["train_pairs"]),
        "negative_pairs": sum(pair["label"] == 0.0 for pair in published["train_pairs"]),
        "max_pair_tokens": max(row["pair_tokens"] for row in published["pair_provenance"]),
        "source_pages_visually_reviewed": len(review_receipt["source_pages_visually_reviewed"]),
        "blocker_ids": [row["id"] for row in blocked],
        "blocker_reasons": {row["id"]: row["blockers"] for row in blocked},
        "verification": verification,
        "previous_r5_artifacts_preserved": True,
        "parent_questions_preserved": True,
        "provider_calls": 0,
        "ocr_rerun": False,
        "gold_test_text_opened": False,
    }


if __name__ == "__main__":
    print(json.dumps(publish_remaining50_r6(Path.cwd()), ensure_ascii=False, indent=2))
