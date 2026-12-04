from tools.data.verify_train432_train_exposure_reviews import verify


def _fixture():
    packets = [{
        "query_id": "v3-val-001", "split": "validation",
        "required_facts": [{"fact": "a"}, {"fact": "b"}],
        "candidates": [{"candidate_id": "t1", "passage_sha256": "h1"},
                       {"candidate_id": "t2", "passage_sha256": "h2"}],
    }]
    rows = [
        {"query_id": "v3-val-001", "candidate_id": "t1", "passage_sha256": "h1",
         "verdict": "POTENTIAL_PARTIAL_EXPOSURE", "supported_eval_fact_indices": [0],
         "reason": "Supports only fact a", "reviewer": "r", "actual_content_read": True},
        {"query_id": "v3-val-001", "candidate_id": "t2", "passage_sha256": "h2",
         "verdict": "NO_MATERIAL_OVERLAP", "supported_eval_fact_indices": [],
         "reason": "Different topic and rule", "reviewer": "r", "actual_content_read": True},
    ]
    return packets, rows


def test_exposure_verifier_validates_complete_candidate_receipts_and_marks_exposed_query_hold():
    packets, rows = _fixture()
    result = verify(packets, [rows])
    assert result["gate"] == "PASS_COMPLETE_BOUNDED_HUMAN_REVIEW"
    assert result["expected_pairs"] == result["reviewed_pairs"] == 2
    assert result["queries_with_potential_exposure"] == 1
    assert result["evaluation_authorized"] is False


def test_exposure_verifier_fails_closed_on_missing_pair_and_bad_full_exposure_indices():
    packets, rows = _fixture()
    result = verify(packets, [rows[:1]])
    assert result["errors"] and any("missing_candidate_reviews" in e for e in result["errors"])
    rows[0]["verdict"] = "POTENTIAL_FULL_EXPOSURE"
    result = verify(packets, [rows])
    assert any("full_exposure_missing_eval_fact" in e for e in result["errors"])
