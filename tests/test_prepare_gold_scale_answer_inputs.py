import pytest

from scripts.prepare_gold_scale_answer_inputs import build_inputs


def test_build_inputs_maps_reviewed_gold_and_selected_retrieval_variant():
    gold = {"cases": [{
        "id": "c1", "question": "Q?", "question_type": "direct", "answerable": True,
        "expected_answer": "A", "expected_citations": ["doc::1"],
        "required_facts": [{"text": "fact", "supported_by": ["doc::1"]}],
    }]}
    report = {"results": [
        {"id": "c1", "variant": "wanted", "any_relevant_at_10": True, "matched_chunk_ids": ["doc::1"]},
        {"id": "c1", "variant": "other", "any_relevant_at_10": False, "matched_chunk_ids": []},
    ]}

    cases, retrieval = build_inputs(gold, report, variant="wanted")

    assert cases[0]["expected_required_facts"] == ["fact"]
    assert cases[0]["expected_refusal"] is False
    assert retrieval == [{
        "case_id": "c1", "variant": "B_parser_only_router_guard", "source_variant": "wanted",
        "hit_at_k": True, "retrieved_citations": ["doc::1"],
    }]


def test_build_inputs_rejects_inconsistent_insufficient_context_label():
    gold = {"cases": [{
        "id": "bad", "question": "Q?", "question_type": "insufficient_context",
        "answerable": True, "expected_answer": "A", "expected_citations": ["doc::1"],
        "required_facts": [{"text": "fact", "supported_by": ["doc::1"]}],
    }]}

    with pytest.raises(ValueError, match="answerability/question_type mismatch: bad"):
        build_inputs(gold, {"results": []}, variant="wanted")
