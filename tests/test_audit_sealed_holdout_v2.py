import pytest
import hashlib
import json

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
    assert first[0]["case_sha256"] == hashlib.sha256(json.dumps(
        {"id": "x", "question": "q", "expected_citations": ["c"]},
        ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def test_invalid_model_verdict_fails_closed():
    with pytest.raises(ValueError):
        audit_cases([{"id": "x"}], {}, model="fixture", requester=lambda **_: {"verdict": "maybe"})


def test_all_fact_level_evidence_is_sent_and_duplicate_ids_rejected():
    seen = []
    def requester(**kwargs):
        seen.append(kwargs["payload"]["evidence"])
        return {"verdict": "pass", "reasons": []}
    case = {"id": "x", "expected_citations": ["a"], "relevant_chunk_ids": ["b"],
            "required_facts": [{"text": "f", "supported_by": ["c"]}],
            "answer_units": [{"text": "u", "supported_by": ["d"]}]}
    audit_cases([case], {cid: {"chunk_id": cid} for cid in "abcd"}, model="fixture", requester=requester)
    assert [row["chunk_id"] for row in seen[0]] == list("abcd")
    with pytest.raises(ValueError, match="duplicate"):
        audit_cases([case, case], {}, model="fixture", requester=requester)


def test_reason_schema_and_merge_completeness():
    with pytest.raises(ValueError, match="invalid audit"):
        audit_cases([{"id": "x"}], {}, model="fixture", requester=lambda **_: {"verdict": "pass", "reasons": [7]})
    with pytest.raises(ValueError, match="duplicate"):
        merge_audits(["x", "x"], {}, {})
    with pytest.raises(ValueError, match="stale"):
        merge_audits(["x"], {"x": {"verdict": "pass"}, "stale": {}}, {})
