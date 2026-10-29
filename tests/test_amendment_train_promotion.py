from copy import deepcopy

from tools.data.amendment_train_promotion import audit_promotion, audit_promoted_dataset


def test_promotion_requires_all_independent_gates_and_zero_overlap():
    result = audit_promotion(
        package_audit={"passed": True, "metrics": {"total_rows": 96, "expansion_rows": 38,
                                                    "cross_set_family_overlap": 0}, "issues": []},
        independent={"passed": True, "rows": 38, "families": 38, "positives": 38,
                     "negatives": 76, "pair384_visible": 38},
        admission={"passed": True, "promoted_family_count": 38, "blocked_family_promoted": 0,
                   "gold_heldout_validation_test_overlap": 0, "issues": []},
        rows=[{"id": str(i), "verified_negatives": [{}, {}]} for i in range(96)],
    )
    assert result["gate"] == "PASS_AUTHORITATIVE_TRAIN_PROMOTION"
    assert result["train_admitted"] is True


def test_overlap_or_label_deficit_blocks_admission():
    result = audit_promotion(
        package_audit={"passed": True, "metrics": {"total_rows": 96, "expansion_rows": 38,
                                                    "cross_set_family_overlap": 1}, "issues": []},
        independent={"passed": True, "rows": 38, "families": 38, "positives": 38,
                     "negatives": 76, "pair384_visible": 38},
        admission={"passed": True, "promoted_family_count": 38, "blocked_family_promoted": 0,
                   "gold_heldout_validation_test_overlap": 0, "issues": []},
        rows=[{"id": str(i), "verified_negatives": [{}]} for i in range(96)],
    )
    assert result["train_admitted"] is False
    assert "family_overlap_nonzero" in result["issues"]
    assert "queries_with_lt2_negatives" in result["issues"]


def _dataset_fixture():
    train = []
    split = {}
    for i in range(96):
        expansion = i >= 58
        family = f"train-family-{i}"
        chunk = f"chunk-{i}"
        train.append({
            "id": f"q-{i}", "canonical_family": family,
            "package_origin": "expansion-authoring-reviewed" if expansion else "frozen-prior",
            "fact_revision_sha256": "a" * 64, "train_admitted": True, "current_split": "train",
            "positive": {"positive_chunk_id": chunk, "passage": f"positive {i}"},
            "verified_negatives": [
                {"label": "negative", "verified": True, "supported_fact_indexes": [], "passage": f"negative A {i}"},
                {"label": "negative", "verified": True, "supported_fact_indexes": [], "passage": f"negative B {i}"},
            ],
        })
        split[chunk] = {"chunk_id": chunk, "split": "train", "canonical_family": family}
    validation = [{"query_id": f"v-{i}"} for i in range(20)]
    test = [{"query_id": f"t-{i}"} for i in range(30)]
    evaluation = [{"case_id": row["query_id"], "candidates": [{"canonical_family": "heldout-family"}]}
                  for row in validation + test]
    baseline = {"passed": True, "gate": "PASS_UNFINETUNED_BASELINE", "validation": {"rows": 20},
                "test": {"rows": 30}, "training_lineage": None}
    admission = {"passed": True, "promoted_family_count": 38, "gold_heldout_validation_test_overlap": 0}
    return train, validation, test, evaluation, baseline, split, admission


def _audit(fixture, **overrides):
    train, validation, test, evaluation, baseline, split, admission = fixture
    args = dict(train_rows=train, validation_rows=validation, test_rows=test, eval_rows=evaluation,
                baseline_result=baseline, split_by_chunk=split, admission=admission,
                manifests_reproducible=True, baseline_hash_matches=True)
    args.update(overrides)
    return audit_promoted_dataset(**args)


def test_reconstructed_dataset_contract_passes_valid_rows():
    result = _audit(_dataset_fixture())
    assert result["gate"] == "PASS_DATASET_CONTRACT"
    assert result["expansion_train_rows"] == 38
    assert result["queries_with_lt2_verified_negatives"] == 0


def test_reconstructed_dataset_contract_detects_corrupt_negative_label():
    fixture = list(_dataset_fixture())
    fixture[0] = deepcopy(fixture[0])
    fixture[0][0]["verified_negatives"][0]["label"] = "partial"
    result = _audit(tuple(fixture))
    assert result["passed"] is False
    assert "label_contract_failed" in result["issues"]
    assert result["partial_coerced"] == 1


def test_reconstructed_dataset_contract_detects_family_overlap():
    fixture = list(_dataset_fixture())
    fixture[3] = deepcopy(fixture[3])
    fixture[3][0]["candidates"][0]["canonical_family"] = fixture[0][0]["canonical_family"]
    result = _audit(tuple(fixture))
    assert result["passed"] is False
    assert "family_split_overlap" in result["issues"]
    assert result["family_overlap_count"] == 1


def test_reconstructed_dataset_contract_detects_baseline_hash_corruption():
    result = _audit(_dataset_fixture(), baseline_hash_matches=False)
    assert result["passed"] is False
    assert "baseline_not_recorded_or_hash_mismatch" in result["issues"]


def test_reconstructed_dataset_contract_detects_admission_content_corruption():
    result = _audit(_dataset_fixture(), admission_content_issues=["admission_content_mismatch:q-58:query"])
    assert result["passed"] is False
    assert "admission_content_mismatch" in result["issues"]
