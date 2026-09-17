from scripts.build_corpus_v2_sealed_holdout import case_citations, select_cases


def test_holdout_excludes_review_failures_missing_citations_and_profile_overlap():
    cases = [
        {"id": "clean", "answerable": True, "expected_citations": ["chunk-clean"]},
        {"id": "refusal", "answerable": False, "expected_citations": []},
        {"id": "profile", "answerable": True, "expected_citations": ["chunk-profile"]},
        {"id": "missing", "answerable": True, "expected_citations": ["chunk-missing"]},
        {"id": "review", "answerable": True, "expected_citations": ["chunk-clean"]},
    ]
    decisions = {
        case_id: {"verdict": "pass"}
        for case_id in ("clean", "refusal", "profile", "missing")
    }

    selected, excluded = select_cases(
        cases,
        decisions=decisions,
        corpus_ids={"chunk-clean", "chunk-profile"},
        profile_targets={"chunk-profile"},
    )

    assert [case["id"] for case in selected] == ["clean", "refusal"]
    reasons = {row["id"]: row["reasons"] for row in excluded}
    assert reasons["profile"] == ["evidence_profile_target_overlap"]
    assert reasons["missing"] == ["citation_missing_from_corpus_v2"]
    assert reasons["review"] == ["gemini_review_not_pass"]


def test_case_citations_collects_all_supported_evidence_fields():
    case = {
        "expected_citations": ["a"],
        "relevant_chunk_ids": ["b"],
        "required_facts": [{"supported_by": ["c"]}],
        "answer_units": [{"supported_by": ["d"]}],
    }

    assert case_citations(case) == {"a", "b", "c", "d"}
