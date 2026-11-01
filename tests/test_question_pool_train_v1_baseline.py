from __future__ import annotations

import pytest

from tools.eval.question_pool_train_v1_baseline import (
    BaselineGateError,
    compute_ranking_metrics,
    decompose_ranking_failures,
    validate_eval_role,
    build_selection_contract,
)


def test_ranking_metrics_separates_miss_from_reranker_miss() -> None:
    rows = [
        {
            "case_id": "success",
            "relevant_chunk_ids": ["gold"],
            "candidate_pool_ids": ["gold", "other"],
            "reranked_top_ids": ["gold", "other"],
        },
        {
            "case_id": "reranker_miss",
            "relevant_chunk_ids": ["gold"],
            "candidate_pool_ids": ["other", "gold"],
            "reranked_top_ids": ["other", "noise"],
        },
        {
            "case_id": "retrieval_miss",
            "relevant_chunk_ids": ["missing"],
            "candidate_pool_ids": ["other"],
            "reranked_top_ids": ["other"],
        },
    ]

    failures = decompose_ranking_failures(rows, candidate_k=2, final_k=2)

    assert failures == {
        "retrieval_misses": ["retrieval_miss"],
        "reranker_misses_after_retrieval": ["reranker_miss"],
        "topk_regressions": ["reranker_miss"],
    }


def test_ranking_metrics_uses_multiple_relevant_chunks_for_ndcg() -> None:
    rows = [
        {
            "case_id": "multi",
            "relevant_chunk_ids": ["a", "b"],
            "ranked_chunk_ids": ["b", "noise", "a"],
        }
    ]

    metrics = compute_ranking_metrics(rows, k=3)

    assert metrics["hits"] == 1
    assert metrics["mrr"] == pytest.approx(1.0)
    assert metrics["ndcg"] == pytest.approx((1 + 1 / 2) / (1 + 1 / 1.584962500721156))


def test_test_set_is_rejected_for_baseline_tuning() -> None:
    with pytest.raises(BaselineGateError, match="test_set_must_remain_sealed"):
        validate_eval_role("test")


def test_only_validation_role_can_be_used_for_model_selection() -> None:
    assert validate_eval_role("validation") == "validation"
    with pytest.raises(BaselineGateError, match="unsupported_eval_role"):
        validate_eval_role("train")


@pytest.mark.parametrize("baseline,expected_gate", [
    (0.9815, "STOP_NOT_MET_VALIDATION_HEADROOM"),
    (0.98, "PASS_SELECTION_TARGET_FEASIBILITY"),
    (0.8, "PASS_SELECTION_TARGET_FEASIBILITY"),
])
def test_selection_contract_detects_unreachable_target_without_lowering_it(baseline, expected_gate):
    contract = build_selection_contract({
        "conditional_reranking_top10": {"ndcg": baseline, "recall": 1.0},
        "candidate_retrieval": {"20": {"recall": 1.0}},
        "case_count": 40, "scope": "source-relative", "baseline_model_sha256": "a" * 64,
    })
    assert contract["feasibility_gate"] == expected_gate
    assert contract["minimum_absolute_improvement"] == 0.02
    assert contract["minimum_candidate_value"] == pytest.approx(baseline + 0.02)
