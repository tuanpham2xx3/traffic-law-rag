import pytest

from scripts.build_gold_scale_retrieval_view import build_view


def test_builds_only_answerable_reviewed_cases():
    gold = {"cases": [
        {"id": "a", "status": "human_reviewed_pilot", "answerable": True,
         "question": "q", "question_type": "direct", "expected_citations": ["x"],
         "required_facts": [{"text": "f", "supported_by": ["x"]}]},
        {"id": "b", "status": "human_reviewed_pilot", "answerable": False,
         "question": "q2", "question_type": "insufficient_context", "expected_citations": ["y"]},
    ]}
    view, manifest = build_view(gold, {"x", "y"})
    assert len(view["cases"]) == 1
    assert view["cases"][0]["relevant_chunk_ids"] == ["x"]
    assert manifest["excluded_ids"] == ["b"]
    assert manifest["selected_cases"] == 1
    assert manifest["excluded_cases"] == 1
    assert manifest["excluded_answerable"] == 0
    assert manifest["excluded_unanswerable"] == 1


def test_builds_only_unanswerable_cases_for_abstention_retrieval():
    gold = {"cases": [
        {"id": "a", "status": "human_reviewed_pilot", "answerable": True,
         "question": "q", "expected_citations": ["x"]},
        {"id": "b", "status": "human_reviewed_pilot", "answerable": False,
         "question": "q2", "question_type": "insufficient_context", "expected_citations": ["y"],
         "required_facts": [{"text": "f", "supported_by": ["y"]}]},
    ]}
    view, manifest = build_view(gold, {"x", "y"}, answerable=False)
    assert [case["id"] for case in view["cases"]] == ["b"]
    assert manifest["selected_answerable"] is False
    assert manifest["selected_cases"] == 1
    assert manifest["excluded_cases"] == 1
    assert manifest["excluded_answerable"] == 1
    assert manifest["excluded_unanswerable"] == 0


def test_fails_on_missing_chunk_or_unreviewed_case():
    case = {"id": "a", "status": "human_reviewed_pilot", "answerable": True,
            "question": "q", "expected_citations": ["x"]}
    with pytest.raises(ValueError, match="Missing citation"):
        build_view({"cases": [case]}, set())
    with pytest.raises(ValueError, match="fully human-reviewed"):
        build_view({"cases": [{**case, "status": "provisional"}]}, {"x"})


def test_fails_on_answerability_question_type_mismatch():
    case = {
        "id": "bad", "status": "human_reviewed_pilot", "answerable": True,
        "question": "q", "question_type": "insufficient_context",
        "expected_citations": ["x"],
    }
    with pytest.raises(ValueError, match="answerability/question_type mismatch"):
        build_view({"cases": [case]}, {"x"})
