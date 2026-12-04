import pytest
from tools.eval.finalize_validity_peer_review import payload


def test_objects_and_complete_fence():
    assert payload({'sources': []}) == {'sources': []}
    assert payload({'answer': '```json\n{"sources": []}\n```', 'citations': []}) == {'sources': []}


def test_truncated_model_answer_is_not_repaired():
    with pytest.raises(ValueError, match='truncated'):
        payload({'answer': '```json\n{"sources": [{"chunk_id'})


def test_no_hidden_response_fallback():
    with pytest.raises(ValueError): payload({'citations': []})
