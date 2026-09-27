from scripts.analyze_gold_retrieval_funnel import all_locations_hit, canonical_location, classify_failure, location_hits


def test_canonical_location_ignores_split_suffix_and_build_chunk_number():
    assert canonical_location("TT-13-2025-BCA-P1::dieu_5::khoan_1::0042") == "TT-13-2025-BCA::dieu_5::khoan_1"
    assert canonical_location("ND-241-2025::dieu_7::khoan_2::abc") == "ND-241-2025::dieu_7::khoan_2::abc"


def test_location_hits_accepts_equivalent_build_chunk_ids():
    assert location_hits(
        ["TT-79-2024-BCA::dieu_6::khoan_4::0046"],
        ["TT-79-2024-BCA::dieu_6::khoan_4::9012"],
    ) == {"TT-79-2024-BCA::dieu_6::khoan_4"}


def test_all_locations_hit_requires_every_distinct_expected_location():
    expected = ["LAW-X::dieu_1::khoan_1::0001", "LAW-X::dieu_1::khoan_2::0002"]
    assert not all_locations_hit(expected, ["LAW-X::dieu_1::khoan_1::9001"])
    assert all_locations_hit(
        expected,
        ["LAW-X::dieu_1::khoan_1::9001", "LAW-X::dieu_1::khoan_2::9002"],
    )


def test_classify_failure_reports_first_failed_stage():
    expected = ["LAW-X::dieu_1::0001"]
    common = {"expected": expected, "corpus_ids": ["LAW-X::dieu_1::9999"]}
    assert classify_failure(**common, candidate_ids=[], reranker_input_ids=[], ranked_ids=[], selected_ids=[], cited_ids=[]) == "candidate_50_miss"
    assert classify_failure(**common, candidate_ids=expected, reranker_input_ids=[], ranked_ids=[], selected_ids=[], cited_ids=[]) == "reranker_input_20_miss"
    assert classify_failure(**common, candidate_ids=expected, reranker_input_ids=expected, ranked_ids=[], selected_ids=[], cited_ids=[]) == "reranked_10_miss"
    assert classify_failure(**common, candidate_ids=expected, reranker_input_ids=expected, ranked_ids=expected, selected_ids=[], cited_ids=[]) == "selector_miss"
    assert classify_failure(**common, candidate_ids=expected, reranker_input_ids=expected, ranked_ids=expected, selected_ids=expected, cited_ids=[]) == "citation_miss"
    assert classify_failure(**common, candidate_ids=expected, reranker_input_ids=expected, ranked_ids=expected, selected_ids=expected, cited_ids=expected) == "success"


def test_unscored_generation_is_explicit():
    expected = ["LAW-X::dieu_1::0001"]
    assert classify_failure(
        expected=expected,
        corpus_ids=expected,
        candidate_ids=expected,
        reranker_input_ids=expected,
        ranked_ids=expected,
        selected_ids=expected,
        cited_ids=None,
    ) == "selected_not_generation_scored"
