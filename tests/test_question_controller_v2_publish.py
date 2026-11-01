import hashlib
import json

import pytest

from tools.data.question_controller_v2_batch import build_lifecycle_batch
from tools.data.question_controller_v2_publish import publish_current_controller
from tools.data.verify_question_controller_current import verify_current_controller


def _hash(row):
    return hashlib.sha256(json.dumps(row, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode()).hexdigest()


def _fixture(root, gate_count=2):
    parents = [{"id": f"q-{i:03d}"} for i in range(100)]
    pilots = []
    for parent in parents[:gate_count]:
        pilots.append({
            "id": parent["id"], "parent_question_sha256": _hash(parent),
            "fact_revision_sha256": "b" * 64, "source_valid": True, "gate_valid": True,
            "query": f"query {parent['id']}?", "required_facts": [{"fact": "one fact", "quote": "quote"}],
            "tokenizer_sha256": "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7",
            "gate_results": {name: name != "controller_admission" for name in (
                "source", "unit", "labels", "pair384", "split_witness", "protected_scope",
                "controller_admission")},
            "train_admitted": False, "disposition": "BLOCKED",
            "blockers": ["awaiting_controller_publication"],
            "candidates": [
                {"label": "positive", "passage": "quote", "verified": True,
                 "supported_fact_indexes": [0], "fact_revision_sha256": "b" * 64,
                 "runtime_pair384": {"tokens": 10, "max_length": 384,
                                     "tokenizer_sha256": "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7",
                                     "entire_passage_visible": True}},
                {"label": "negative", "passage": "unrelated A", "verified": True,
                 "supported_fact_indexes": [], "fact_revision_sha256": "b" * 64,
                 "reason": "supports no facts", "runtime_pair384": {"tokens": 11, "max_length": 384,
                                     "tokenizer_sha256": "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7",
                                     "entire_passage_visible": True}},
                {"label": "negative", "passage": "unrelated B", "verified": True,
                 "supported_fact_indexes": [], "fact_revision_sha256": "b" * 64,
                 "reason": "supports no facts", "runtime_pair384": {"tokens": 12, "max_length": 384,
                                     "tokenizer_sha256": "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7",
                                     "entire_passage_visible": True}},
            ],
        })
    batch = build_lifecycle_batch(parents, pilots)
    rev = root / "reports/question-pool-controller-v2/merged100-r1"
    rev.mkdir(parents=True)
    rows_path = rev / "questions.lifecycle-prepublication.jsonl"
    rows_path.write_text("".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                                   for r in batch["lifecycle_rows"]), encoding="utf-8")
    summary_path = rev / "summary.json"
    summary_path.write_text("{}\n", encoding="utf-8")
    manifest = {"schema": "question-controller-merged100-manifest-v1",
                "outputs": {rows_path.name: hashlib.sha256(rows_path.read_bytes()).hexdigest(),
                            summary_path.name: hashlib.sha256(summary_path.read_bytes()).hexdigest()}}
    (rev / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return rev


def test_publish_admits_only_reviewed_gate_valid_rows_and_pins_one_controller(tmp_path):
    rev = _fixture(tmp_path)
    result = publish_current_controller(rev, {"schema": "registry", "entries": [],
                                               "current_controller_count": 0})

    assert result["summary"]["question_count"] == 100
    assert result["summary"]["train_admitted"] == 2
    assert result["summary"]["blocked"] == 98
    assert len(result["train_rows"]) == 2
    assert len(result["train_pairs"]) == 6
    assert sorted({row["label"] for row in result["train_pairs"]}) == [0.0, 1.0]
    assert result["registry"]["current_controller_count"] == 1
    assert result["verified"]["verified"] is True
    receipt = tmp_path / "reports/question-pool-controller-v2/merged100-r1/current-r1/receipt.md"
    assert receipt.is_file()
    assert "not revalidated" in receipt.read_text(encoding="utf-8")
    verification = verify_current_controller(tmp_path)
    assert verification["verified"] is True
    assert verification["counts"]["train_pairs"] == 6


def test_publish_rejects_controller_pointer_when_another_controller_is_current(tmp_path):
    rev = _fixture(tmp_path)
    registry = {"schema": "registry", "entries": [{"role": "controller", "status": "CURRENT"}],
                "current_controller_count": 1}
    with pytest.raises(ValueError, match="current_controller_already_exists"):
        publish_current_controller(rev, registry)


def test_publish_rejects_prepublication_manifest_drift(tmp_path):
    rev = _fixture(tmp_path)
    (rev / "questions.lifecycle-prepublication.jsonl").write_text("drift\n", encoding="utf-8")
    with pytest.raises(ValueError, match="input_manifest_hash_mismatch"):
        publish_current_controller(rev, {"entries": [], "current_controller_count": 0})


def test_readonly_verifier_detects_pair_dataset_hash_drift(tmp_path):
    rev = _fixture(tmp_path)
    publish_current_controller(rev, {"schema": "registry", "entries": [],
                                     "current_controller_count": 0})
    pair_path = tmp_path / "reports/question-pool-controller-v2/merged100-r1/current-r1/train-pairs.jsonl"
    pair_path.write_text("drift\n", encoding="utf-8")
    result = verify_current_controller(tmp_path)
    assert result["verified"] is False
    assert "pointer_hash_mismatch:train_pairs" in result["issues"]
