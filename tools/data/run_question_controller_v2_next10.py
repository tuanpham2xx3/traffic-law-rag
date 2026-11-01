"""Run the next-ten review and publish an immutable merged100 r2 controller."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.question_controller_v2_next10 import build_next10_rows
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


def publish_next10(root: Path, *, tokenizer_path: Path = TOKENIZER) -> dict[str, Any]:
    root = root.resolve()
    current_verification = verify_current_controller(root)
    if not current_verification["verified"] or current_verification["counts"].get("train_admitted") != 5:
        raise ValueError(f"expected_verified_r1_five_question_controller:{current_verification}")
    pointer_path = root / BASE / "current-controller.json"
    pointer = json.loads(pointer_path.read_text(encoding="utf-8"))
    if pointer.get("revision") != "current-merged100-r1":
        raise ValueError("unexpected_current_controller_revision")

    previous_files = {key: (root / pointer[key]).read_bytes()
                      for key in ("controller_path", "train_dataset_path", "train_pairs_path", "registry_path")}
    previous_registry = json.loads(previous_files["registry_path"].decode("utf-8"))
    previous_train = [json.loads(line) for line in previous_files["train_dataset_path"].decode("utf-8").splitlines() if line.strip()]
    if len(previous_train) != 5:
        raise ValueError("r1_train_question_count_mismatch")
    carried = []
    for source in previous_train:
        row = json.loads(json.dumps(source, ensure_ascii=False))
        row["gate_results"]["controller_admission"] = False
        row["train_admitted"] = False
        row["disposition"] = "BLOCKED"
        row["blockers"] = ["awaiting_controller_publication"]
        row["assessment_status"] = "pilot_quality_gates_verified"
        row.pop("controller_admission_basis", None)
        carried.append(row)

    new_rows, review_receipt = build_next10_rows(root, tokenizer_path=tokenizer_path)
    admitted_rows, gate_evidence = build_admission_derivative(root, new_rows)
    for row in admitted_rows:
        if (row["gate_valid"] is not True or row["source_valid"] is not True
                or row["gate_results"].get("controller_admission") is not False
                or row["train_admitted"] is not False):
            raise ValueError(f"next10_prepublication_gate_invalid:{row['id']}")
        row["assessment_status"] = "pilot_quality_gates_verified"

    parent_rows = [json.loads(line) for line in
                   (root / "reports/unified37-merged100-v3/questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    batch = build_lifecycle_batch(parent_rows, [*carried, *admitted_rows], revision="merged100-r2")
    revision_dir = root / BASE / "merged100-r2"
    if revision_dir.exists():
        raise ValueError("merged100_r2_revision_already_exists")
    revision_dir.mkdir(parents=True)
    (revision_dir / "reviewed-next10.jsonl").write_bytes(_jsonl_bytes(admitted_rows))
    evidence = {"report": gate_evidence["report"],
                "derived_appendix_witnesses": gate_evidence["report"]["derived_appendix_witnesses"],
                "split_witnesses": list(gate_evidence["split_index"].values()),
                "protected_scope_evidence": gate_evidence["protected_registry"],
                "relation_registry": gate_evidence["relation_registry"],
                "provider_calls": 0, "gold_test_text_opened": False}
    (revision_dir / "admission-evidence.json").write_bytes(_json_bytes(evidence))
    (revision_dir / "review-receipt.json").write_bytes(_json_bytes(review_receipt))
    lifecycle_path = revision_dir / "questions.lifecycle-prepublication.jsonl"
    lifecycle_path.write_bytes(_jsonl_bytes(batch["lifecycle_rows"]))
    summary_path = revision_dir / "summary.json"
    summary_path.write_bytes(_json_bytes(batch["summary"]))
    manifest = {"schema": "question-controller-merged100-manifest-v1",
                "revision": "merged100-r2",
                "outputs": {path.name: _sha(path.read_bytes()) for path in (
                    lifecycle_path, summary_path, revision_dir / "reviewed-next10.jsonl",
                    revision_dir / "admission-evidence.json", revision_dir / "review-receipt.json")},
                "provider_calls": 0, "gold_test_text_opened": False}
    (revision_dir / "manifest.json").write_bytes(_json_bytes(manifest))

    result = publish_current_controller(revision_dir, previous_registry,
                                        revision="current-merged100-r2")
    verification = verify_current_controller(root)
    if not verification["verified"]:
        raise ValueError(f"published_current_controller_verification_failed:{verification}")
    if verification["counts"].get("train_admitted") != 15:
        raise ValueError(f"published_admitted_question_count_mismatch:{verification['counts']}")
    for key, prior_bytes in previous_files.items():
        current = root / pointer[key]
        if current.read_bytes() != prior_bytes:
            raise ValueError(f"prior_r1_artifact_bytes_changed:{key}")
    return {"review_receipt": review_receipt,
            "new_question_ids": [row["id"] for row in admitted_rows],
            "new_question_label_counts": {row["id"]: row["label_counts"] for row in admitted_rows},
            "admission_report": gate_evidence["report"],
            "summary": result["summary"],
            "verification": verification,
            "previous_r1_bytes_preserved": True,
            "provider_calls": 0, "gold_test_text_opened": False}


if __name__ == "__main__":
    result = publish_next10(Path.cwd())
    print(json.dumps(result, ensure_ascii=False, indent=2))
