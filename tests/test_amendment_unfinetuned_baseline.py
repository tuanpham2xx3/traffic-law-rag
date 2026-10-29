import hashlib
import json

import pytest

from tools.eval.amendment_unfinetuned_baseline import evaluate_rows, validate_contract


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_evaluate_rows_reports_all_required_metrics():
    candidates = [{"chunk_id": f"c{i}", "passage": f"p{i}"} for i in range(10)]
    rows = [{"query_id": "q", "query": "question", "relevant_chunk_ids": ["c1", "c3"], "candidates": candidates}]
    result = evaluate_rows(rows, lambda _query, passages: [10 - i for i, _ in enumerate(passages)])
    assert result["rows"] == 1
    assert result["recall_at_10"] == 1.0
    assert result["mrr_at_10"] == 0.5
    assert 0 < result["ndcg_at_10"] < 1
    assert result["all_hit_at_10"] == 1.0


def test_evaluate_rows_rejects_missing_positive_or_short_pool():
    rows = [{"query_id": "q", "query": "x", "relevant_chunk_ids": ["missing"],
             "candidates": [{"chunk_id": str(i), "passage": "p"} for i in range(10)]}]
    with pytest.raises(ValueError, match="positive_missing"):
        evaluate_rows(rows, lambda _q, passages: [0.0] * len(passages))


def test_no_evidence_control_is_scored_but_excluded_from_ranking_metrics():
    candidates = [{"chunk_id": f"c{i}", "passage": f"p{i}",
                   "label": "negative" if i < 2 else "unlabeled", "verified": i < 2} for i in range(10)]
    rows = [{"query_id": "control", "query": "question", "case_mode": "no_evidence_control",
             "relevant_chunk_ids": [], "candidates": candidates},
            {"query_id": "evidence", "query": "question", "case_mode": "evidence_rerank",
             "relevant_chunk_ids": ["c0"], "candidates": candidates}]
    result = evaluate_rows(rows, lambda _query, passages: [10 - i for i, _ in enumerate(passages)])
    assert result["rows"] == 2
    assert result["evidence_rows"] == 1
    assert result["control_rows"] == 1
    assert result["control_ranking_metrics_excluded"] == 1
    assert result["controls"][0]["verified_negative_count"] == 2


def test_contract_pins_unfinetuned_model_tokenizer_and_data(tmp_path):
    files = {}
    for name in ("validation", "test", "model", "tokenizer"):
        path = tmp_path / name
        path.write_text(name, encoding="utf-8")
        files[name] = path
    contract = {
        "schema": "amendment-unfinetuned-baseline-contract-v1",
        "model_role": "unfinetuned_base",
        "training_lineage": None,
        "runtime": {"pair_mode": "query_passage", "max_length": 384},
        "inputs": {name: {"path": str(path), "sha256": sha(path)} for name, path in files.items()},
    }
    assert validate_contract(contract, tmp_path)["passed"] is True
    contract["inputs"]["test"]["sha256"] = "0" * 64
    assert "hash_mismatch:test" in validate_contract(contract, tmp_path)["issues"]


def test_contract_rejects_finetuned_or_missing_inputs(tmp_path):
    contract = {"schema": "amendment-unfinetuned-baseline-contract-v1", "model_role": "trained",
                "training_lineage": "train-v1", "runtime": {"pair_mode": "query_passage", "max_length": 384},
                "inputs": {}}
    result = validate_contract(contract, tmp_path)
    assert result["passed"] is False
    assert "model_role_not_unfinetuned_base" in result["issues"]
    assert "unfinetuned_model_has_training_lineage" in result["issues"]
