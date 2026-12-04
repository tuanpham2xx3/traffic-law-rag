import pytest

from tools.eval.adapt_amendment_eval_baseline import adapt


def row(mode="evidence_rerank", split="validation"):
    candidates = [{"chunk_id": f"c{i}", "passage": f"p{i}", "label": "unlabeled", "verified": False}
                  for i in range(10)]
    if mode == "evidence_rerank":
        candidates[0].update(label="positive", verified=True)
    else:
        candidates[0].update(label="negative", verified=True)
    return {"case_id": "q", "question": "query", "case_mode": mode, "split": split,
            "candidates": candidates, "source_binding_revision": "r1"}


def test_adapter_preserves_positive_and_control_without_inventing_label():
    result = adapt([row(), row("no_evidence_control", "test")])
    assert result["validation"][0]["relevant_chunk_ids"] == ["c0"]
    assert result["test"][0]["relevant_chunk_ids"] == []


def test_adapter_rejects_control_with_positive():
    bad = row("no_evidence_control")
    bad["candidates"][1]["label"] = "positive"
    with pytest.raises(ValueError, match="control_with_positive"):
        adapt([bad])
