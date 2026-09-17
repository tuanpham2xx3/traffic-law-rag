import pytest

from scripts.audit_sealed_holdout_v2_9router import audit_cases, merge_audits


def test_merge_preserves_disagreement_and_missing_verdict():
    merged = merge_audits(["a", "b", "c"], {"a": {"verdict": "pass"}, "b": {"verdict": "pass"}}, {"a": {"verdict": "pass"}, "b": {"verdict": "risk"}})
    assert not merged["a"]["needs_human_review"]
    assert merged["b"]["needs_human_review"]
    assert (merged["b"]["pass_1_verdict"], merged["b"]["pass_2_verdict"]) == ("pass", "risk")
    assert merged["c"]["needs_human_review"]


def test_passes_are_isolated_and_rows_traceable():
    seen = []
    def requester(*, prompt, payload, model):
        seen.append((prompt, payload))
        return {"verdict": "pass", "reasons": [], "usage": {"total_tokens": 3}}
    first, second = audit_cases([{"id": "x", "question": "q", "expected_citations": ["c"]}], {"c": {"text": "source"}}, model="fixture", requester=requester)
    assert len(seen) == 2 and seen[0][0] != seen[1][0]
    assert all("verdict" not in payload for _, payload in seen)
    assert first[0]["audit_pass"] == 1 and second[0]["audit_pass"] == 2
    assert first[0]["prompt_sha256"] != second[0]["prompt_sha256"]
    assert first[0]["usage"]["total_tokens"] == 3


def test_invalid_model_verdict_fails_closed():
    with pytest.raises(ValueError):
        audit_cases([{"id": "x"}], {}, model="fixture", requester=lambda **_: {"verdict": "maybe"})
