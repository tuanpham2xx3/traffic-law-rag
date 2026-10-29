import pytest
from tools.data.amendment_dataset_contract import audit_dataset_contract


def fixtures():
    train = []
    split = {}
    for index in range(58):
        chunk = f"train-chunk-{index}"
        split[chunk] = {"split": "train", "canonical_family": f"train-family-{index}"}
        train.append({
            "id": f"train-{index}",
            "positive": {"positive_chunk_id": chunk},
            "verified_negatives": [
                {"label": "negative", "verified_negative": True, "candidate_split": "train", "candidate_passage_visible": f"a-{index}"},
                {"label": "negative", "verified_negative": True, "candidate_split": "train", "candidate_passage_visible": f"b-{index}"},
            ],
            "train_admitted": False,
        })
    validation = [{"query_id": f"val-{index}"} for index in range(20)]
    test = [{"query_id": f"test-{index}"} for index in range(30)]
    evaluation = [{"case_id": row["query_id"], "candidates": [
        {"canonical_family": f"eval-family-{row['query_id']}", "label": "positive"}
    ]} for row in validation + test]
    baseline = {"gate": "PASS_UNFINETUNED_BASELINE", "passed": True,
                "validation": {"rows": 20}, "test": {"rows": 30},
                "training_lineage": None, "train_admitted": False}
    return train, validation, test, evaluation, baseline, split


def call(**changes):
    train, validation, test, evaluation, baseline, split = fixtures()
    values = dict(train_rows=train, validation_rows=validation, test_rows=test,
                  eval_rows=evaluation, baseline_result=baseline, split_by_chunk=split,
                  manifest_reproducible=True, pinned_hashes_match=True)
    values.update(changes)
    return audit_dataset_contract(**values)


def test_contract_passes_only_exact_58_20_30_and_keeps_train_locked():
    result = call()
    assert result["gate"] == "PASS_DATASET_CONTRACT"
    assert result["metrics"]["train_rows"] == 58
    assert result["metrics"]["validation_rows"] == 20
    assert result["metrics"]["test_rows"] == 30
    assert result["metrics"]["queries_with_lt2"] == 0
    assert result["metrics"]["partial_coerced"] == 0
    assert result["baseline_recorded"] is True
    assert result["manifest_reproducible"] is True
    assert result["train_admitted"] is False


def test_family_overlap_blocks_contract():
    train, validation, test, evaluation, baseline, split = fixtures()
    evaluation[0]["candidates"][0]["canonical_family"] = "train-family-0"
    result = call(train_rows=train, validation_rows=validation, test_rows=test,
                  eval_rows=evaluation, baseline_result=baseline, split_by_chunk=split)
    assert result["gate"] == "STOP_NOT_MET_DATASET_CONTRACT"
    assert result["metrics"]["family_overlap_count"] == 1


@pytest.mark.parametrize("change,issue", [
    ({"manifest_reproducible": False}, "manifest_not_reproducible"),
    ({"pinned_hashes_match": False}, "pinned_hash_mismatch"),
    ({"baseline_result": {"passed": False}}, "baseline_not_recorded"),
])
def test_integrity_or_baseline_failure_blocks(change, issue):
    result = call(**change)
    assert issue in result["issues"]
    assert result["passed"] is False


def test_partial_or_fewer_than_two_negatives_blocks():
    train, *_ = fixtures()
    train[0]["verified_negatives"] = [{"label": "partial", "candidate_passage_visible": "a"}]
    result = call(train_rows=train)
    assert result["metrics"]["queries_with_lt2"] == 1
    assert result["metrics"]["partial_coerced"] == 1
    assert "negative_contract_failed" in result["issues"]
