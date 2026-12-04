import hashlib
import json
from pathlib import Path

import pytest

from tools.data.verify_wave7_train_admission import VerificationError, verify_admission


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / (
    "reports/reranker-balanced-v1/source-expansion-v1/tvpl-crosscheck-v1/"
    "amendment-harness-v1/source-relative-question-wave7-train-admission-v2"
)


def test_real_wave7_admission_is_complete_and_isolated():
    result = verify_admission(PACKAGE, verify_inputs=True)

    assert result["passed"] is True
    assert result["new_train_queries"] == 50
    assert result["new_positive_candidates"] == 50
    assert result["new_negative_candidates"] == 100
    assert result["combined_train_queries"] == 232
    assert result["combined_training_pairs"] == 741
    assert result["evaluation_overlap"] == {"gold": 0, "heldout": 0, "validation": 0, "test": 0}


def test_harness_rejects_output_hash_tampering(tmp_path: Path):
    package = tmp_path / "package"
    package.mkdir()
    payload = b'{"id":"q1"}\n'
    (package / "train.jsonl").write_bytes(payload)
    manifest = {
        "schema": "source-relative-wave7-train-admission-manifest-v1",
        "inputs": {},
        "outputs": {"train.jsonl": hashlib.sha256(payload).hexdigest()},
        "train_admitted": True,
        "reranker_train_dataset_admitted": True,
    }
    (package / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    (package / "train.jsonl").write_bytes(payload + b"tampered")

    with pytest.raises(VerificationError, match="output_hash_mismatch:train.jsonl"):
        verify_admission(package, verify_inputs=False)


def test_harness_rejects_positive_used_as_negative(tmp_path: Path):
    package = tmp_path / "package"
    package.mkdir()
    row = {
        "id": "q1",
        "query": "Câu hỏi?",
        "required_facts": [{"fact": "A", "quote": "A"}],
        "canonical_family": "DOC::dieu_1",
        "train_admitted": True,
        "split": "train",
        "candidates": [
            {"chunk_id": "p", "label": "positive", "passage": "A", "verified": True},
            {"chunk_id": "p", "label": "negative", "passage": "A", "verified": True, "supported_fact_indexes": []},
            {"chunk_id": "n2", "label": "negative", "passage": "B", "verified": True, "supported_fact_indexes": []},
        ],
    }
    data = (json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8")
    (package / "new-train-rows.jsonl").write_bytes(data)
    manifest = {
        "schema": "source-relative-wave7-train-admission-manifest-v1",
        "inputs": {},
        "outputs": {"new-train-rows.jsonl": hashlib.sha256(data).hexdigest()},
        "train_admitted": True,
        "reranker_train_dataset_admitted": True,
    }
    (package / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    with pytest.raises(VerificationError, match="candidate_chunk_label_collision:q1:p"):
        verify_admission(package, verify_inputs=False, require_complete_package=False)
