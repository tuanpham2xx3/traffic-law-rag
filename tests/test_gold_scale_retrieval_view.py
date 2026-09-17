import pytest

from scripts.build_gold_scale_retrieval_view import build_view


def test_builds_only_answerable_reviewed_cases():
    gold = {"cases": [
        {"id": "a", "status": "human_reviewed_pilot", "answerable": True,
         "question": "q", "question_type": "direct", "expected_citations": ["x"],
         "required_facts": [{"text": "f", "supported_by": ["x"]}]},
        {"id": "b", "status": "human_reviewed_pilot", "answerable": False,
         "question": "q2", "expected_citations": ["y"]},
    ]}
    view, manifest = build_view(gold, {"x", "y"})
    assert len(view["cases"]) == 1
    assert view["cases"][0]["relevant_chunk_ids"] == ["x"]
    assert manifest["excluded_ids"] == ["b"]


def test_fails_on_missing_chunk_or_unreviewed_case():
    case = {"id": "a", "status": "human_reviewed_pilot", "answerable": True,
            "question": "q", "expected_citations": ["x"]}
    with pytest.raises(ValueError, match="Missing citation"):
        build_view({"cases": [case]}, set())
    with pytest.raises(ValueError, match="fully human-reviewed"):
        build_view({"cases": [{**case, "status": "provisional"}]}, {"x"})
