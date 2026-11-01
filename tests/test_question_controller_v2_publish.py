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
    summary_path.write_text(json.dumps({"question_count": len(batch["lifecycle_rows"])}) + "\n", encoding="utf-8")
    manifest = {"schema": "question-controller-merged100-manifest-v1",
                "question_count": len(batch["lifecycle_rows"]),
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


def test_publish_keeps_partial_candidate_in_controller_but_excludes_it_from_pairs(tmp_path):
    rev = _fixture(tmp_path, gate_count=1)
    rows_path = rev / "questions.lifecycle-prepublication.jsonl"
    rows = [json.loads(line) for line in rows_path.read_text(encoding="utf-8").splitlines()]
    row = rows[0]
    row["required_facts"].append({"fact": "second fact", "quote": "second quote"})
    row["fact_revision_sha256"] = "c" * 64
    for candidate in row["candidates"]:
        candidate["fact_revision_sha256"] = "c" * 64
        if candidate["label"] == "positive":
            candidate["passage"] = "quote and second quote"
            candidate["supported_fact_indexes"] = [0, 1]
            candidate["runtime_pair384"]["tokens"] = 15
    partial = {
        "label": "partial", "passage": "quote only", "verified": True,
        "uncertain": False, "supported_fact_indexes": [0],
        "fact_revision_sha256": "c" * 64, "reason": "supports only fact zero",
        "runtime_pair384": {"tokens": 10, "max_length": 384,
                             "tokenizer_sha256": "344e3feb078b84a4c30158f5b85f3dbaeee7a1d2689e0a0a9ebb8a0d63a8faf7",
                             "entire_passage_visible": True},
    }
    row["candidates"].append(partial)
    rows_path.write_text("".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n"
                                   for r in rows), encoding="utf-8")
    manifest = json.loads((rev / "manifest.json").read_text(encoding="utf-8"))
    manifest["outputs"][rows_path.name] = hashlib.sha256(rows_path.read_bytes()).hexdigest()
    (rev / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = publish_current_controller(rev, {"schema": "registry", "entries": [],
                                               "current_controller_count": 0})

    assert len(result["train_pairs"]) == 3
    assert sum(p["label"] == 0.0 for p in result["train_pairs"]) == 2
    assert any(c["label"] == "partial" for c in result["train_rows"][0]["candidates"])
    assert verify_current_controller(tmp_path)["verified"] is True


def test_publish_r2_supersedes_previous_registry_controller_without_rewriting_r1(tmp_path):
    rev1 = _fixture(tmp_path)
    first = publish_current_controller(rev1, {"schema": "registry", "entries": [],
                                               "current_controller_count": 0})
    old_controller_hash = first["pointer"]["controller_sha256"]
    old_registry_path = tmp_path / first["pointer"]["registry_path"]
    old_registry_bytes = old_registry_path.read_bytes()
    old_registry = json.loads(old_registry_bytes.decode("utf-8"))

    rev2 = rev1.parent / "merged100-r2"
    rev2.mkdir()
    source = tmp_path / "reports/question-pool-controller-v2/merged100-r1"
    for name in ("questions.lifecycle-prepublication.jsonl", "summary.json", "manifest.json"):
        (rev2 / name).write_bytes((source / name).read_bytes())
    second = publish_current_controller(rev2, old_registry, revision="current-merged100-r2")

    assert second["pointer"]["revision"] == "current-merged100-r2"
    assert second["pointer"]["controller_path"].endswith("current-r2/questions.lifecycle.jsonl")
    assert second["pointer"]["controller_sha256"] == old_controller_hash
    assert (tmp_path / first["pointer"]["controller_path"]).is_file()
    assert old_registry_path.read_bytes() == old_registry_bytes
    assert verify_current_controller(tmp_path)["verified"] is True
    assert json.loads((tmp_path / "reports/question-pool-controller-v2/current-controller.json").read_text())["revision"] == "current-merged100-r2"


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


def test_publish_and_verify_support_a_150_question_controller(tmp_path):
    rev = _fixture(tmp_path, gate_count=2)
    first = publish_current_controller(rev, {"schema": "registry", "entries": [],
                                               "current_controller_count": 0})
    source_path = tmp_path / first["pointer"]["controller_path"]
    source_rows = [json.loads(line) for line in source_path.read_text(encoding="utf-8").splitlines()]
    for row in source_rows:
        if row["train_admitted"] is True:
            row["assessment_status"] = "carried_forward_current_controller"
    for index in range(50):
        parent = {"id": f"extra-{index:03d}"}
        source_rows.append({
            "id": parent["id"],
            "parent_question_sha256": _hash(parent),
            "assessment_status": "not_revalidated_in_current_controller_revision",
            "gate_results": {name: False for name in (
                "source", "unit", "labels", "pair384", "split_witness",
                "protected_scope", "controller_admission")},
            "source_valid": False,
            "gate_valid": False,
            "train_admitted": False,
            "disposition": "BLOCKED",
            "blockers": ["not_reviewed"],
        })
    rev = rev.parent / "merged150-r2"
    rev.mkdir()
    rows_path = rev / "questions.lifecycle-prepublication.jsonl"
    rows_path.write_text("".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in source_rows), encoding="utf-8")
    summary_path = rev / "summary.json"
    summary_path.write_text(json.dumps({"question_count": 150}) + "\n", encoding="utf-8")
    manifest = {"question_count": 150,
                "outputs": {rows_path.name: hashlib.sha256(rows_path.read_bytes()).hexdigest(),
                            summary_path.name: hashlib.sha256(summary_path.read_bytes()).hexdigest()}}
    (rev / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    result = publish_current_controller(
        rev, json.loads((tmp_path / first["pointer"]["registry_path"]).read_text(encoding="utf-8")),
        revision="current-merged150-r2",
    )

    assert result["summary"]["question_count"] == 150
    assert result["summary"]["train_admitted"] == 2
    assert result["summary"]["carried_forward_count"] == 2
    assert result["summary"]["blocked"] == 148
    assert verify_current_controller(tmp_path)["verified"] is True


def test_publish_preserves_rows_carried_from_a_verified_current_controller(tmp_path):
    rev1 = _fixture(tmp_path, gate_count=2)
    first = publish_current_controller(rev1, {"schema": "registry", "entries": [],
                                               "current_controller_count": 0})
    old_dir = tmp_path / "reports/question-pool-controller-v2/merged100-r1/current-r1"
    rows = [json.loads(line) for line in (old_dir / "questions.lifecycle.jsonl").read_text(encoding="utf-8").splitlines()]
    for row in rows:
        if row["train_admitted"] is True:
            row["assessment_status"] = "carried_forward_current_controller"
    rev2 = rev1.parent / "merged100-r2"
    rev2.mkdir()
    lifecycle_path = rev2 / "questions.lifecycle-prepublication.jsonl"
    lifecycle_path.write_text("".join(json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n" for row in rows), encoding="utf-8")
    summary_path = rev2 / "summary.json"
    summary_path.write_text(json.dumps({"question_count": 100}) + "\n", encoding="utf-8")
    manifest = {"question_count": 100, "outputs": {
        lifecycle_path.name: hashlib.sha256(lifecycle_path.read_bytes()).hexdigest(),
        summary_path.name: hashlib.sha256(summary_path.read_bytes()).hexdigest(),
    }}
    (rev2 / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    old_registry = json.loads((tmp_path / first["pointer"]["registry_path"]).read_text(encoding="utf-8"))

    result = publish_current_controller(rev2, old_registry, revision="current-merged100-r2")

    assert result["summary"]["train_admitted"] == 2
    assert result["summary"]["carried_forward_count"] == 2
    assert verify_current_controller(tmp_path)["verified"] is True


def test_readonly_verifier_detects_pair_dataset_hash_drift(tmp_path):
    rev = _fixture(tmp_path)
    publish_current_controller(rev, {"schema": "registry", "entries": [],
                                     "current_controller_count": 0})
    pair_path = tmp_path / "reports/question-pool-controller-v2/merged100-r1/current-r1/train-pairs.jsonl"
    pair_path.write_text("drift\n", encoding="utf-8")
    result = verify_current_controller(tmp_path)
    assert result["verified"] is False
    assert "pointer_hash_mismatch:train_pairs" in result["issues"]
