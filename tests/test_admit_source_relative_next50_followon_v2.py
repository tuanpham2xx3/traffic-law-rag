from __future__ import annotations

import pytest

from tools.data import admit_source_relative_next50_followon_v2 as admission
from tools.data.amendment_question_worker import validate_case


def test_negative_pair_uses_target_query(monkeypatch):
    seen = {}

    def fake_pair_visible(tokenizer, query, passage):
        seen["query"] = query
        return passage, 17

    monkeypatch.setattr(admission, "pair_visible", fake_pair_visible)
    visible, tokens = admission.visible_negative_pair(object(), "target query", "candidate passage")
    assert seen["query"] == "target query"
    assert visible == "candidate passage"
    assert tokens == 17


def test_negative_pair_rejects_truncation(monkeypatch):
    monkeypatch.setattr(admission, "pair_visible", lambda tokenizer, query, passage: (passage[:-1], 17))
    with pytest.raises(ValueError, match="negative_candidate_truncated_for_target_query"):
        admission.visible_negative_pair(object(), "target query", "candidate passage")


def test_shared_question_contract_rejects_more_than_four_facts():
    packet = {"source": {"passage": "source text"}}
    case = {"query": "question", "required_facts": [{"fact": f"f{i}", "quote": "source text"} for i in range(5)]}
    errors, visible = validate_case(packet, case, object())
    assert errors == ["facts_missing"]
    assert visible == ""
