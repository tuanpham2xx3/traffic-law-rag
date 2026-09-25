from scripts.build_selector_miss_fixture import build, classify


def test_classify_has_no_unknown_bucket() -> None:
    row = {
        "query_group": "direct",
        "expected_locations": ["ND-168-2024::dieu_10"],
        "selected_ids": ["ND-168-2024::dieu_6::0001"],
    }
    assert classify(row, "Người đi bộ không chấp hành đèn tín hiệu") == "claim_ranking"


def test_build_collects_misses_candidate_gaps_and_recovered_controls() -> None:
    report = {
        "schema_version": "gold-retrieval-funnel-v1",
        "rows": [
            {"case_id": "a", "query_group": "exhaustive_list", "failure_stage": "selector_miss", "selector_hit": False, "expected_locations": ["LAW-X::dieu_1"], "ranked_ids": [], "selected_ids": [], "selector_reason_code": "x"},
            {"case_id": "b", "query_group": "direct", "failure_stage": "candidate_50_miss", "selector_hit": False, "expected_locations": ["LAW-X::dieu_2"]},
            {"case_id": "c", "query_group": "direct", "failure_stage": "selected_not_generation_scored", "selector_hit": True, "expected_locations": ["LAW-X::dieu_3"], "selected_ids": ["LAW-X::dieu_3::1"]},
        ],
    }
    baseline = {"rows": [{"case_id": "c", "selector_hit": False}]}
    cases = [{"case_id": key, "query": key} for key in "abc"]
    result = build(report, cases, baseline)
    assert result["selector_miss_count"] == 1
    assert result["candidate_miss_count"] == 1
    assert result["recovered_control_count"] == 1
    assert result["category_counts"] == {"exhaustive_bundle": 1}
