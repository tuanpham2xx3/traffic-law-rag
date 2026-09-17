import pytest

from scripts.split_gold_ai_audit import split_cases


def test_split_does_not_promote_ai_pass_to_human_approval():
    gold = {"cases": [{"id": "a", "status": "provisional_ai_generated"}, {"id": "b"}]}
    decisions = [{"id": "a", "verdict": "pass"}, {"id": "b", "verdict": "needs_fix", "severity": "high"}]
    passed, risks = split_cases(gold, decisions)
    assert passed["cases"][0]["status"] == "provisional_ai_generated"
    assert risks["cases"][0]["severity"] == "high"


def test_missing_decision_fails_closed():
    with pytest.raises(ValueError):
        split_cases({"cases": [{"id": "a"}]}, [])
